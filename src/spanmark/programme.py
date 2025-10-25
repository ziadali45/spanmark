"""Inspection programme: who is due, and bulk scheduling.

A bridge is due for a kind when it has no open inspection of that
kind and either it was never completed or the last completion's
next-due date has arrived. Bulk scheduling creates the missing
inspections in one transaction and reports exactly what it created
and what it skipped, never a silent partial programme.
"""

from __future__ import annotations

from typing import Any

from spanmark import inspections
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_actor,
    require_choice,
    require_count,
    require_finite_range,
    require_text,
    require_window,
    state_result,
)

_DUE_SQL = """
SELECT b.id AS bridge_id, b.code AS bridge_code,
       MAX(i.completed_on) AS last_completed_on,
       MAX(i.next_due_on) AS next_due_on
FROM bridges b
LEFT JOIN inspections i
  ON i.bridge_id = b.id AND i.kind = ? AND i.status = 'completed'
WHERE b.status != 'retired'
  AND NOT EXISTS (
      SELECT 1 FROM inspections o
      WHERE o.bridge_id = b.id AND o.kind = ?
        AND o.status IN ('scheduled', 'in_progress')
  )
GROUP BY b.id, b.code
HAVING last_completed_on IS NULL OR next_due_on <= ?
ORDER BY next_due_on IS NOT NULL, next_due_on, b.code
"""


def due_bridges(store: Store, *, kind: str, as_of: str) -> list[dict[str, Any]]:
    kind = require_choice(kind, "kind", inspections.INSPECTION_KINDS)
    day = parse_date(as_of, "as_of").isoformat()
    rows = store.fetch_all(_DUE_SQL, (kind, kind, day))
    for row in rows:
        row.update(
            state_result(
                "never_inspected" if row["last_completed_on"] is None else "inspection_due",
                kind=kind,
                never_inspected=row["last_completed_on"] is None,
            )
        )
    return rows


def schedule_programme(
    store: Store,
    *,
    actor: str,
    kind: str,
    inspector: str,
    scheduled_on: str,
    due_on: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    inspector = require_text(inspector, "inspector", max_length=120)
    scheduled, due = require_window(
        scheduled_on, due_on, start_field="scheduled_on", end_field="due_on"
    )
    created: list[dict[str, Any]] = []
    bridge_codes: list[str] = []
    with store.transaction():
        for row in due_bridges(store, kind=kind, as_of=scheduled.isoformat()):
            created.append(
                inspections.schedule_inspection(
                    store,
                    actor=actor,
                    bridge_id=int(row["bridge_id"]),
                    kind=kind,
                    inspector=inspector,
                    scheduled_on=scheduled.isoformat(),
                    due_on=due.isoformat(),
                )
            )
            bridge_codes.append(str(row["bridge_code"]))
    return state_result(
        "programme_scheduled" if created else "nothing_due_to_schedule",
        kind=kind,
        scheduled=len(created),
        bridge_codes=sorted(bridge_codes),
        inspection_ids=[int(row["id"]) for row in created],
    )


def inspector_capacity(
    *,
    bridges_due: int,
    inspectors_available: int,
    inspections_per_inspector_week: float,
    weeks_available: float,
    report_days_per_inspection: float,
    working_days_per_week: float,
) -> dict[str, Any]:
    """Whether the due list fits the inspector team that exists.

    Inspection programmes are usually written as if
    inspectors were elastic. The fieldwork is only part of
    the load: every inspection carries report days that
    compete with the next bridge, so capacity stated in
    inspections per week must be discounted by the writing
    each one generates. Comparing the due list with that
    honest capacity states the shortfall in inspector-weeks,
    the unit a manager can actually buy, borrow, or defer
    against. Where the list fits only by consuming every
    week, the programme has no slack for the findings that
    demand re-inspection, and the verdict says so before
    the season discovers it.
    """
    due = require_count(bridges_due, "bridges_due", max_count=100_000, min_count=0)
    inspectors = require_count(inspectors_available, "inspectors_available", max_count=10_000)
    weekly_rate = require_finite_range(
        inspections_per_inspector_week, "inspections_per_inspector_week", 0.1, 50.0
    )
    weeks = require_finite_range(weeks_available, "weeks_available", 0.0, 104.0)
    report_days = require_finite_range(
        report_days_per_inspection, "report_days_per_inspection", 0.0, 30.0
    )
    working_days = require_finite_range(working_days_per_week, "working_days_per_week", 1.0, 7.0)
    field_days_each = working_days / weekly_rate
    cycle_days_each = field_days_each + report_days
    capacity_each_week = working_days / cycle_days_each
    total_capacity = inspectors * weeks * capacity_each_week
    shortfall = due - total_capacity
    utilisation = due / total_capacity if total_capacity else 0.0
    if shortfall > 0.0:
        verdict = "due_list_exceeds_inspector_capacity"
    elif utilisation >= 0.9:
        verdict = "programme_consumes_all_capacity"
    elif utilisation >= 0.6:
        verdict = "programme_fits_with_slack"
    else:
        verdict = "capacity_well_ahead_of_due_list"
    return state_result(
        verdict,
        capacity_inspections=round(total_capacity, 1),
        shortfall_inspections=round(max(shortfall, 0.0), 1),
        inspector_weeks_needed=round(due / capacity_each_week, 2),
        inspector_weeks_available=round(inspectors * weeks, 2),
        utilisation_share=round(utilisation, 4),
    )


def inspector_succession(
    *,
    inspectors_total: int,
    inspectors_over_sixty: int,
    inspectors_under_five_years_experience: int,
    bridges_per_inspector: float,
    training_pipeline_per_year: int,
) -> dict[str, Any]:
    """Whether inspection capacity survives its own retirements.

    Inspection judgement is tacit: the experienced
    inspector hears the hollow note the checklist
    cannot name. A workforce concentrated over sixty
    with a thin training pipeline loses that judgement
    in a cliff, not a slope, and bridges per inspector
    states how much network each remaining pair of eyes
    must cover. Junior share cuts the other way — a
    workforce mostly under five years has energy
    without calibration, and its condition scores drift
    until paired inspections anchor them.
    """
    total = require_finite_range(float(inspectors_total), "inspectors_total", 1.0, 100_000.0)
    older = require_finite_range(
        float(inspectors_over_sixty), "inspectors_over_sixty", 0.0, 100_000.0
    )
    junior = require_finite_range(
        float(inspectors_under_five_years_experience),
        "inspectors_under_five_years_experience",
        0.0,
        100_000.0,
    )
    load = require_finite_range(bridges_per_inspector, "bridges_per_inspector", 0.0, 100_000.0)
    pipeline = require_finite_range(
        float(training_pipeline_per_year), "training_pipeline_per_year", 0.0, 100_000.0
    )
    older_share = older / total
    junior_share = junior / total
    replacement_years = older / pipeline if pipeline else None
    if older_share >= 0.4 and (replacement_years is None or replacement_years > 5.0):
        verdict = "retirement_cliff_without_pipeline"
    elif junior_share >= 0.6:
        verdict = "workforce_junior_calibration_risk"
    elif load >= 100.0:
        verdict = "bridges_per_inspector_unwatchable"
    elif older_share >= 0.3:
        verdict = "succession_planning_due"
    else:
        verdict = "inspector_succession_sound"
    return state_result(
        verdict,
        over_sixty_share=round(older_share, 4),
        junior_share=round(junior_share, 4),
        replacement_years=round(replacement_years, 2) if replacement_years else None,
        bridges_per_inspector=load,
    )


def inspection_seasonality(
    *,
    inspections_by_quarter_peak_share: float,
    weather_lost_days_per_year: float,
    daylight_limited_months: int,
    backlog_cleared_in_summer_share: float,
    overtime_hours_share: float,
) -> dict[str, Any]:
    """Whether the inspection year fits the seasons it lives in.

    Inspections bunch into fair weather and long
    days; a programme planned evenly across quarters
    that reality delivers in one is a summer crunch
    with winter paperwork. Weather-lost days state
    the contingency the calendar needs; overtime
    share states whether the crunch is staffed or
    merely suffered.
    """
    peak = require_finite_range(
        inspections_by_quarter_peak_share, "inspections_by_quarter_peak_share", 0.0, 1.0
    )
    weather = require_finite_range(
        weather_lost_days_per_year, "weather_lost_days_per_year", 0.0, 366.0
    )
    daylight = require_finite_range(
        float(daylight_limited_months), "daylight_limited_months", 0.0, 12.0
    )
    summer = require_finite_range(
        backlog_cleared_in_summer_share, "backlog_cleared_in_summer_share", 0.0, 1.0
    )
    overtime = require_finite_range(overtime_hours_share, "overtime_hours_share", 0.0, 1.0)
    if peak >= 0.5 and overtime >= 0.2:
        verdict = "summer_crunch_staffed_by_overtime"
    elif weather >= 30.0:
        verdict = "month_a_year_lost_to_weather"
    elif peak >= 0.5:
        verdict = "half_the_year_in_one_quarter"
    elif summer >= 0.8:
        verdict = "backlog_waits_for_summer"
    else:
        verdict = "inspection_seasonality_managed"
    return state_result(
        verdict,
        peak_quarter_share=peak,
        weather_lost_days_per_year=weather,
        daylight_limited_months=int(daylight),
    )
