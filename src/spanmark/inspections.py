"""Inspection programme: scheduling, completion, overdue detection.

Each inspection kind has a statutory-style interval; completing an
inspection derives the next due date from the completion date, never
from the scheduled date, so a late inspection does not compress the
following cycle.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    optional_choice,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_text,
    require_window,
    rows_with_state,
    state_result,
)

INSPECTION_KINDS = ("routine", "in_depth", "fracture_critical", "underwater", "damage")
INTERVAL_MONTHS = {
    "routine": 24,
    "in_depth": 72,
    "fracture_critical": 24,
    "underwater": 60,
    "damage": 6,
}
INSPECTION_STATUSES = ("scheduled", "in_progress", "completed", "cancelled")


def schedule_inspection(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    inspector: str,
    scheduled_on: str,
    due_on: str,
) -> dict[str, Any]:
    kind = require_choice(kind, "kind", INSPECTION_KINDS)
    scheduled, due = require_window(
        scheduled_on, due_on, start_field="scheduled_on", end_field="due_on"
    )
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": kind,
        "inspector": require_text(inspector, "inspector", max_length=120),
        "scheduled_on": scheduled.isoformat(),
        "due_on": due.isoformat(),
        "status": "scheduled",
        "notes": "",
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id)
        if bridge["status"] == "retired":
            raise ValidationError("cannot schedule an inspection for a retired bridge")
        clash = store.fetch_one(
            "SELECT id FROM inspections WHERE bridge_id = ? AND kind = ? "
            "AND status IN ('scheduled', 'in_progress')",
            (bridge_id, kind),
        )
        if clash is not None:
            raise ValidationError(f"an open {kind} inspection already exists for this bridge")
        return store.create_row("inspections", values, actor, "inspection", kind, "schedule")


def _transition(
    store: Store, actor: str, inspection_id: int, allowed: tuple[str, ...], target: str
) -> dict[str, Any]:
    inspection = store.require_row("inspections", inspection_id)
    if inspection["status"] not in allowed:
        raise StateError(f"inspection is {inspection['status']}; cannot move to {target}")
    values = {"status": target}
    return store.update_row("inspections", inspection_id, values, actor, "inspection", "", target)


def start_inspection(store: Store, *, actor: str, inspection_id: int) -> dict[str, Any]:
    with store.transaction():
        return _transition(store, actor, inspection_id, ("scheduled",), "in_progress")


def cancel_inspection(store: Store, *, actor: str, inspection_id: int) -> dict[str, Any]:
    with store.transaction():
        return _transition(store, actor, inspection_id, ("scheduled", "in_progress"), "cancelled")


def complete_inspection(
    store: Store,
    *,
    actor: str,
    inspection_id: int,
    completed_on: str,
    condition: int,
    notes: str = "",
) -> dict[str, Any]:
    condition = require_int_range(condition, "condition", 0, 9)
    with store.transaction():
        inspection = store.require_row("inspections", inspection_id)
        if inspection["status"] not in ("scheduled", "in_progress"):
            raise StateError(f"inspection is {inspection['status']}; cannot complete")
        _scheduled, completed = require_window(
            str(inspection["scheduled_on"]),
            completed_on,
            start_field="scheduled_on",
            end_field="completed_on",
        )
        next_due = add_months(completed, INTERVAL_MONTHS[str(inspection["kind"])])
        values = {
            "status": "completed",
            "completed_on": completed.isoformat(),
            "condition": condition,
            "next_due_on": next_due.isoformat(),
            "notes": notes.strip(),
        }
        detail = f"condition {condition}"
        return store.update_row(
            "inspections", inspection_id, values, actor, "inspection", detail, "complete"
        )


def list_inspections(
    store: Store, *, bridge_id: int | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    optional_choice(status, "status", INSPECTION_STATUSES)
    return rows_with_state(
        store.fetch_all(
            """
            SELECT i.*, b.code AS bridge_code FROM inspections i
            JOIN bridges b ON b.id = i.bridge_id
            WHERE (? IS NULL OR i.bridge_id = ?) AND (? IS NULL OR i.status = ?)
            ORDER BY i.due_on, i.id
            """,
            (bridge_id, bridge_id, status, status),
        ),
        lambda row: f"inspection_{row['status']}",
    )


def overdue_inspections(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Open inspections past due, with whole days overdue computed in SQL."""
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT i.*, b.code AS bridge_code,
               CAST(julianday(?) - julianday(i.due_on) AS INTEGER) AS days_overdue
        FROM inspections i JOIN bridges b ON b.id = i.bridge_id
        WHERE i.status IN ('scheduled', 'in_progress') AND i.due_on < ?
        ORDER BY days_overdue DESC, i.id
        """,
        (day, day),
    )


def interval_extension_risk(
    *,
    current_interval_months: int,
    proposed_interval_months: int,
    defect_arrival_per_year: float,
    detection_share: float,
    consequence_cents: int,
) -> dict[str, Any]:
    """Expected undetected-defect exposure from a longer interval.

    Extending an inspection interval saves visits with
    certainty and buys risk in expectation: defects arrive
    through the gap, and the longer the gap the longer each
    one sits undetected. The average undetected age is half
    the interval, so exposure grows with the square of the
    interval once arrivals are counted — doubling the gap
    quadruples the defect-years at risk, which is the fact
    interval debates usually miss. Detection share discounts
    what an inspection would have caught anyway, and pricing
    the added exposure beside the visits saved states the
    trade in one currency instead of letting the saving
    arrive as money and the risk arrive as adjectives.
    """
    current = require_int_range(current_interval_months, "current_interval_months", 1, 240)
    proposed = require_int_range(proposed_interval_months, "proposed_interval_months", 1, 240)
    arrivals = require_finite_range(
        defect_arrival_per_year, "defect_arrival_per_year", 0.0, 1_000.0
    )
    detection = require_finite_range(detection_share, "detection_share", 0.0, 1.0)
    consequence = require_finite_range(float(consequence_cents), "consequence_cents", 0.0, 1e12)

    def exposure_defect_years(interval_months: int) -> float:
        years = interval_months / 12.0
        return arrivals * years * years / 2.0 * detection

    added_exposure = exposure_defect_years(proposed) - exposure_defect_years(current)
    visits_saved_per_decade = 120.0 / current - 120.0 / proposed
    expected_added_cost = added_exposure * consequence
    if proposed <= current:
        verdict = "interval_not_extended"
    elif added_exposure >= 1.0:
        verdict = "extension_adds_material_exposure"
    elif added_exposure > 0.0:
        verdict = "extension_adds_modest_exposure"
    else:
        verdict = "extension_adds_no_exposure"
    return state_result(
        verdict,
        exposure_now_defect_years=round(exposure_defect_years(current), 4),
        exposure_proposed_defect_years=round(exposure_defect_years(proposed), 4),
        added_exposure_defect_years=round(added_exposure, 4),
        visits_saved_per_decade=round(visits_saved_per_decade, 2),
        expected_added_cost_cents=round(expected_added_cost),
    )


def inspection_yield(
    *,
    inspections_completed: int,
    inspections_with_new_severe_defect: int,
    inspections_with_no_findings: int,
    repeat_defect_share: float,
    median_days_to_report: float,
) -> dict[str, Any]:
    """Whether inspections are finding what they exist to find.

    An inspection programme that rarely finds severe
    defects is either blessed with a sound network or
    not looking where deterioration lives, and the
    no-findings share separates the stories only when
    read against network age. Repeat findings are the
    sharper signal: the same defect recorded again at
    the next visit means inspection is documenting
    decline rather than triggering repair. Report delay
    completes the picture, because a severe finding
    that waits months in a report queue has the same
    effect as one never made, with better filing.
    """
    completed = require_finite_range(
        float(inspections_completed), "inspections_completed", 1.0, 1_000_000.0
    )
    severe = require_finite_range(
        float(inspections_with_new_severe_defect),
        "inspections_with_new_severe_defect",
        0.0,
        1_000_000.0,
    )
    clean = require_finite_range(
        float(inspections_with_no_findings), "inspections_with_no_findings", 0.0, 1_000_000.0
    )
    repeat = require_finite_range(repeat_defect_share, "repeat_defect_share", 0.0, 1.0)
    report_days = require_finite_range(
        median_days_to_report, "median_days_to_report", 0.0, 10_000.0
    )
    severe_share = severe / completed
    clean_share = clean / completed
    if repeat >= 0.4:
        verdict = "inspections_documenting_not_triggering"
    elif report_days >= 90.0:
        verdict = "findings_waiting_in_report_queue"
    elif clean_share >= 0.8 and severe_share < 0.02:
        verdict = "yield_suspiciously_clean_check_coverage"
    elif severe_share >= 0.1:
        verdict = "inspections_finding_serious_defects"
    else:
        verdict = "inspection_yield_ordinary"
    return state_result(
        verdict,
        severe_finding_share=round(severe_share, 4),
        no_findings_share=round(clean_share, 4),
        repeat_defect_share=repeat,
        median_days_to_report=report_days,
    )


def inspection_consistency(
    *,
    bridges_double_inspected: int,
    condition_score_spread_points: float,
    severe_agreement_share: float,
    inspector_pairs: int,
    years_since_calibration: float,
) -> dict[str, Any]:
    """Whether two inspectors see the same bridge.

    Double inspection states agreement where it
    matters: severe findings. Score spread states
    calibration drift; years since calibration
    states whether drift is surprising. A programme
    whose severe agreement is coin-flip is sorting
    bridges by inspector, not condition.
    """
    double = require_finite_range(
        float(bridges_double_inspected), "bridges_double_inspected", 0.0, 1_000_000.0
    )
    spread = require_finite_range(
        condition_score_spread_points, "condition_score_spread_points", 0.0, 100.0
    )
    agreement = require_finite_range(severe_agreement_share, "severe_agreement_share", 0.0, 1.0)
    pairs = require_finite_range(float(inspector_pairs), "inspector_pairs", 0.0, 100_000.0)
    years = require_finite_range(years_since_calibration, "years_since_calibration", 0.0, 1_000.0)
    if double < 10:
        verdict = "consistency_unmeasured_too_few_doubles"
    elif agreement < 0.6:
        verdict = "severe_agreement_near_coin_flip"
    elif spread >= 20.0:
        verdict = "score_spread_calibration_drift"
    elif years >= 5.0:
        verdict = "calibration_half_decade_stale"
    else:
        verdict = "inspectors_see_same_bridge"
    return state_result(
        verdict,
        severe_agreement_share=agreement,
        condition_score_spread_points=spread,
        inspector_pairs=int(pairs),
    )
