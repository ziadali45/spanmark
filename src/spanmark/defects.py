"""Defects found on elements, tracked from discovery to repair."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_choice,
    parse_date,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_text,
    rows_with_state,
    state_result,
)

DEFECT_CATEGORIES = (
    "crack",
    "corrosion",
    "section_loss",
    "scour",
    "spall",
    "deformation",
    "bearing_failure",
    "joint_failure",
    "coating_failure",
    "other",
)
DEFECT_STATUSES = ("open", "monitor", "repair_planned", "repaired", "closed")
# Severity 1 is most urgent. A defect may only close after repair, or
# after monitoring shows it stable; open defects cannot vanish.
DEFECT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("monitor", "repair_planned"),
    "monitor": ("open", "repair_planned", "closed"),
    "repair_planned": ("open", "repaired"),
    "repaired": ("closed", "open"),
    "closed": (),
}


def report_defect(
    store: Store,
    *,
    actor: str,
    element_id: int,
    category: str,
    severity: int,
    discovered_on: str,
    description: str,
    estimated_cost_cents: int = 0,
    inspection_id: int | None = None,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "element_id": element_id,
        "inspection_id": inspection_id,
        "category": require_choice(category, "category", DEFECT_CATEGORIES),
        "severity": require_int_range(severity, "severity", 1, 4),
        "status": "open",
        "discovered_on": parse_date(discovered_on, "discovered_on").isoformat(),
        "description": require_text(description, "description", max_length=500),
        "estimated_cost_cents": require_cents(estimated_cost_cents, "estimated_cost_cents"),
    }
    with store.transaction():
        store.require_row("elements", element_id)
        if inspection_id is not None:
            inspection = store.require_row("inspections", inspection_id)
            owner = store.fetch_one(
                "SELECT s.bridge_id AS bridge_id FROM elements e "
                "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
                (element_id,),
            )
            if owner is None or int(owner["bridge_id"]) != int(inspection["bridge_id"]):
                raise ValidationError("inspection belongs to a different bridge")
        detail = f"severity {severity}"
        return store.create_row("defects", values, actor, "defect", detail, "report")


def transition_defect(store: Store, *, actor: str, defect_id: int, status: str) -> dict[str, Any]:
    require_choice(status, "status", DEFECT_STATUSES)
    return store.transition_status(
        "defects", defect_id, status, actor, "defect", DEFECT_TRANSITIONS, "defect"
    )


def list_defects(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    max_severity: int | None = None,
) -> list[dict[str, Any]]:
    optional_choice(status, "status", DEFECT_STATUSES)
    if max_severity is not None:
        require_int_range(max_severity, "max_severity", 1, 4)
    return rows_with_state(
        store.fetch_all(
            """
            SELECT d.*, e.kind AS element_kind, s.number AS span_number,
                   b.code AS bridge_code
            FROM defects d
            JOIN elements e ON e.id = d.element_id
            JOIN spans s ON s.id = e.span_id
            JOIN bridges b ON b.id = s.bridge_id
            WHERE (? IS NULL OR b.id = ?)
              AND (? IS NULL OR d.status = ?)
              AND (? IS NULL OR d.severity <= ?)
            ORDER BY d.severity, d.discovered_on, d.id
            """,
            (bridge_id, bridge_id, status, status, max_severity, max_severity),
        ),
        lambda row: f"defect_{row['status']}",
    )


def recurrence_risk(
    *,
    previous_occurrences: int,
    years_since_first: float,
    root_cause_addressed_share: float,
    repair_cost_cents: int,
    horizon_years: float,
) -> dict[str, Any]:
    """Whether a repaired defect is likely to come back.

    A defect repaired three times in a decade is not three
    defects; it is one cause wearing three invoices. The
    recurrence rate from its own history, discounted by how
    much of the root cause the latest repair actually
    addressed, projects the expected returns inside the
    horizon and prices them at the repair cost. Where the
    cause was untouched, the projection is simply the past
    continuing, and the honest comparison is against the
    capital fix that stops the cycle rather than the next
    repair that restarts it.
    """
    occurrences = require_int_range(previous_occurrences, "previous_occurrences", 0, 10_000)
    span_years = require_finite_range(years_since_first, "years_since_first", 0.0, 200.0)
    addressed = require_finite_range(
        root_cause_addressed_share, "root_cause_addressed_share", 0.0, 1.0
    )
    repair_cost = require_cents(repair_cost_cents, "repair_cost_cents")
    horizon = require_finite_range(horizon_years, "horizon_years", 0.0, 100.0)
    historical_rate = occurrences / span_years if span_years else 0.0
    residual_rate = historical_rate * (1.0 - addressed)
    expected_returns = residual_rate * horizon
    expected_cost = expected_returns * repair_cost
    if occurrences < 2:
        verdict = "no_recurrence_history_yet"
    elif addressed >= 0.9:
        verdict = "root_cause_addressed_cycle_broken"
    elif expected_returns >= 2.0:
        verdict = "recurrence_cycle_will_continue"
    elif expected_returns >= 0.5:
        verdict = "recurrence_likely_within_horizon"
    else:
        verdict = "recurrence_unlikely_within_horizon"
    return state_result(
        verdict,
        historical_rate_per_year=round(historical_rate, 4),
        residual_rate_per_year=round(residual_rate, 4),
        expected_returns_in_horizon=round(expected_returns, 3),
        expected_recurrence_cost_cents=round(expected_cost),
    )


def defect_ageing_profile(
    *,
    open_defects: int,
    defects_over_year_old: int,
    defects_over_five_years_old: int,
    severe_open_defects: int,
    median_age_days: float,
) -> dict[str, Any]:
    """Whether the open-defect backlog is work or archaeology.

    A backlog whose median age is measured in years is
    not a queue awaiting crews; it is a record of
    decisions not taken, and its oldest entries have
    usually been overtaken by the deterioration they
    described. Severe defects ageing alongside trivial
    ones state the sharpest failure, because severity
    exists precisely to jump the queue. The shares over
    one and five years separate a busy season's backlog
    from a structural one: the first clears when crews
    arrive, the second clears only when someone admits
    the work will never be done as scoped and re-scopes
    or closes it honestly.
    """
    total = require_finite_range(float(open_defects), "open_defects", 1.0, 1_000_000.0)
    over_year = require_finite_range(
        float(defects_over_year_old), "defects_over_year_old", 0.0, 1_000_000.0
    )
    over_five = require_finite_range(
        float(defects_over_five_years_old), "defects_over_five_years_old", 0.0, 1_000_000.0
    )
    severe = require_finite_range(
        float(severe_open_defects), "severe_open_defects", 0.0, 1_000_000.0
    )
    median = require_finite_range(median_age_days, "median_age_days", 0.0, 100_000.0)
    over_year_share = over_year / total
    over_five_share = over_five / total
    if severe > 0 and median >= 365.0:
        verdict = "severe_defects_ageing_with_the_rest"
    elif over_five_share >= 0.2:
        verdict = "backlog_is_archaeology_rescope_or_close"
    elif over_year_share >= 0.5:
        verdict = "majority_of_backlog_over_a_year"
    elif median <= 90.0:
        verdict = "backlog_turning_over"
    else:
        verdict = "backlog_ageing_watch"
    return state_result(
        verdict,
        over_year_share=round(over_year_share, 4),
        over_five_years_share=round(over_five_share, 4),
        severe_open_defects=int(severe),
        median_age_days=median,
    )


def defect_triage_quality(
    *,
    defects_reported: int,
    defects_confirmed: int,
    median_triage_days: float,
    severity_upgraded_share: float,
    duplicates_share: float,
) -> dict[str, Any]:
    """Whether defect triage sorts signal from noise.

    Confirmation rate states reporter calibration;
    upgrade share states whether initial severity
    understates; duplicates state whether the
    register already knew. Slow triage with high
    upgrades means severe defects wait in the
    ordinary queue wearing ordinary labels.
    """
    reported = require_finite_range(float(defects_reported), "defects_reported", 1.0, 10_000_000.0)
    confirmed = require_finite_range(
        float(defects_confirmed), "defects_confirmed", 0.0, 10_000_000.0
    )
    triage = require_finite_range(median_triage_days, "median_triage_days", 0.0, 100_000.0)
    upgraded = require_finite_range(severity_upgraded_share, "severity_upgraded_share", 0.0, 1.0)
    duplicates = require_finite_range(duplicates_share, "duplicates_share", 0.0, 1.0)
    confirmation_share = confirmed / reported
    if upgraded >= 0.2 and triage >= 30.0:
        verdict = "severe_defects_wait_in_ordinary_queue"
    elif confirmation_share < 0.5:
        verdict = "half_of_reports_not_defects"
    elif duplicates >= 0.2:
        verdict = "register_rediscovers_known_defects"
    elif triage >= 90.0:
        verdict = "triage_quarter_behind_reporting"
    else:
        verdict = "defect_triage_sound"
    return state_result(
        verdict,
        confirmation_share=round(confirmation_share, 4),
        median_triage_days=triage,
        severity_upgraded_share=upgraded,
    )
