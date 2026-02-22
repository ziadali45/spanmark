"""Inspection programme: who is due, and bulk scheduling.

A bridge is due for a kind when it has no open inspection of that
kind and either it was never completed or the last completion's
next-due date has arrived. Bulk scheduling creates the missing
inspections in one transaction and reports exactly what it created
and what it skipped, never a silent partial programme.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark import inspections
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_actor,
    require_below,
    require_cents,
    require_choice,
    require_count,
    require_days,
    require_finite_range,
    require_fleet,
    require_months,
    require_nonnegative,
    require_population,
    require_positive,
    require_share,
    require_text,
    require_weeks,
    require_whole,
    require_window,
    verdict_result,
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
            verdict_result(
                (row["last_completed_on"] is None, "never_inspected"),
                ok_state="inspection_due",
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
    return verdict_result(
        (bool(created), "programme_scheduled"),
        ok_state="nothing_due_to_schedule",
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
    weeks = require_nonnegative(weeks_available, "weeks_available", max_value=104.0)
    report_days = require_nonnegative(
        report_days_per_inspection, "report_days_per_inspection", max_value=30.0
    )
    working_days = require_finite_range(working_days_per_week, "working_days_per_week", 1.0, 7.0)
    field_days_each = working_days / weekly_rate
    cycle_days_each = field_days_each + report_days
    capacity_each_week = working_days / cycle_days_each
    total_capacity = inspectors * weeks * capacity_each_week
    shortfall = due - total_capacity
    utilisation = due / total_capacity if total_capacity else 0.0
    return verdict_result(
        (shortfall > 0.0, "due_list_exceeds_inspector_capacity"),
        (utilisation >= 0.9, "programme_consumes_all_capacity"),
        (utilisation >= 0.6, "programme_fits_with_slack"),
        ok_state="capacity_well_ahead_of_due_list",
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
    total = require_whole(inspectors_total, "inspectors_total", max_value=100_000.0, min_value=1.0)
    older = require_whole(inspectors_over_sixty, "inspectors_over_sixty", max_value=100_000.0)
    junior = require_whole(
        inspectors_under_five_years_experience,
        "inspectors_under_five_years_experience",
        max_value=100_000.0,
    )
    load = require_nonnegative(bridges_per_inspector, "bridges_per_inspector", max_value=100_000.0)
    pipeline = require_whole(
        training_pipeline_per_year, "training_pipeline_per_year", max_value=100_000.0
    )
    older_share = older / total
    junior_share = junior / total
    replacement_years = older / pipeline if pipeline else None
    return verdict_result(
        (
            older_share >= 0.4 and (replacement_years is None or replacement_years > 5.0),
            "retirement_cliff_without_pipeline",
        ),
        (junior_share >= 0.6, "workforce_junior_calibration_risk"),
        (load >= 100.0, "bridges_per_inspector_unwatchable"),
        (older_share >= 0.3, "succession_planning_due"),
        ok_state="inspector_succession_sound",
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
    peak = require_share(inspections_by_quarter_peak_share, "inspections_by_quarter_peak_share")
    weather = require_nonnegative(
        weather_lost_days_per_year, "weather_lost_days_per_year", max_value=366.0
    )
    daylight = require_whole(daylight_limited_months, "daylight_limited_months", max_value=12.0)
    summer = require_share(backlog_cleared_in_summer_share, "backlog_cleared_in_summer_share")
    overtime = require_share(overtime_hours_share, "overtime_hours_share")
    return verdict_result(
        (peak >= 0.5 and overtime >= 0.2, "summer_crunch_staffed_by_overtime"),
        (weather >= 30.0, "month_a_year_lost_to_weather"),
        (peak >= 0.5, "half_the_year_in_one_quarter"),
        (summer >= 0.8, "backlog_waits_for_summer"),
        ok_state="inspection_seasonality_managed",
        peak_quarter_share=peak,
        weather_lost_days_per_year=weather,
        daylight_limited_months=int(daylight),
    )


def inspection_backlog_clearance(
    *,
    backlog_count: int,
    arrivals_per_month: float,
    completions_per_month: float,
    horizon_months: int,
) -> dict[str, Any]:
    """When an inspection backlog actually clears.

    A backlog is a queue, not a number: new inspections
    arrive while old ones complete, and only the net
    rate clears anything. When completions merely match
    arrivals the backlog is permanent, whatever the
    programme document promises, and the horizon figure
    says so in bridges rather than adjectives.
    """
    backlog = require_count(backlog_count, "backlog_count", max_count=10_000_000, min_count=0)
    arrivals = require_nonnegative(arrivals_per_month, "arrivals_per_month", max_value=100_000.0)
    completions = require_nonnegative(
        completions_per_month, "completions_per_month", max_value=100_000.0
    )
    horizon = require_count(horizon_months, "horizon_months", max_count=600)
    net = completions - arrivals
    months_to_clear = backlog / net if net > 0 else None
    at_horizon = max(backlog - net * horizon, 0.0)
    return verdict_result(
        (backlog > 0 and net <= 0, "backlog_never_clears_at_current_rates"),
        (months_to_clear is not None and months_to_clear > horizon, "backlog_outlives_horizon"),
        (completions > 0 and arrivals / completions >= 0.9, "arrivals_nearly_match_completions"),
        ok_state="backlog_clears_inside_horizon",
        net_clearance_per_month=round(net, 4),
        months_to_clear=round(months_to_clear, 2) if months_to_clear is not None else None,
        backlog_at_horizon=round(at_horizon, 2),
        arrival_share_of_completions=round(arrivals / completions, 4) if completions else None,
    )


def access_window_capacity(
    *,
    required_inspections: int,
    windows_per_year: int,
    hours_per_window: float,
    setup_hours_per_window: float,
    hours_per_inspection: float,
) -> dict[str, Any]:
    """Whether possession windows can hold the inspections.

    Track and lane possessions are bought by the hour
    and spent first on setup: barriers, platforms, and
    safety briefings consume the window before an
    inspector touches steel. Capacity is therefore
    usable hours divided by hours per inspection, and
    a plan that ignores setup overstates itself by
    exactly the setup share.
    """
    required = require_count(required_inspections, "required_inspections", max_count=10_000_000)
    windows = require_count(windows_per_year, "windows_per_year", max_count=10_000)
    hours = require_finite_range(hours_per_window, "hours_per_window", 0.0, 168.0)
    setup = require_finite_range(setup_hours_per_window, "setup_hours_per_window", 0.0, 168.0)
    per_inspection = require_finite_range(
        hours_per_inspection, "hours_per_inspection", 0.01, 1_000.0
    )
    usable = windows * max(hours - setup, 0.0)
    capacity = int(usable // per_inspection)
    return verdict_result(
        (setup >= hours, "setup_consumes_the_whole_window"),
        (capacity < required, "windows_cannot_hold_required_inspections"),
        (capacity == required, "windows_exactly_full_no_slack"),
        (hours > 0 and setup / hours >= 0.4, "setup_eats_two_fifths_of_windows"),
        ok_state="access_windows_hold_the_programme",
        usable_hours=round(usable, 2),
        inspection_capacity=capacity,
        shortfall=required - capacity,
        setup_share=round(setup / hours, 4) if hours else 0.0,
    )


def inspector_utilisation_queue(
    *,
    inspectors: int,
    inspections_per_inspector_year: float,
    demand_per_year: float,
    absence_share: float,
) -> dict[str, Any]:
    """Utilisation where queues start to bite.

    Capacity after absence against demand gives
    utilisation, and waiting grows with utilisation
    over its complement: at eighty percent the queue
    factor is four, at ninety it is nine. A team
    planned at full utilisation has planned a queue
    that never drains.
    """
    team = require_fleet(inspectors, "inspectors")
    rate = require_nonnegative(
        inspections_per_inspector_year, "inspections_per_inspector_year", max_value=100_000.0
    )
    demand = require_nonnegative(demand_per_year, "demand_per_year", max_value=10_000_000.0)
    absence = require_share(absence_share, "absence_share")
    capacity = team * rate * (1.0 - absence)
    utilisation = demand / capacity if capacity else 0.0
    queue_factor = utilisation / (1.0 - utilisation) if utilisation < 1.0 else None
    return verdict_result(
        (capacity == 0, "no_effective_inspector_capacity"),
        (utilisation >= 1.0, "demand_exceeds_effective_capacity"),
        (utilisation >= 0.9, "utilisation_where_queues_explode"),
        (utilisation >= 0.8, "utilisation_leaves_little_slack"),
        ok_state="inspector_utilisation_workable",
        effective_capacity_per_year=round(capacity, 2),
        utilisation_share=round(utilisation, 4),
        queue_factor=round(queue_factor, 4) if queue_factor is not None else None,
        spare_capacity_per_year=round(capacity - demand, 2),
    )


def report_review_turnaround(
    *,
    reports_pending: int,
    arrivals_per_week: float,
    reviewers: int,
    review_hours_each: float,
    hours_per_week_each: float,
) -> dict[str, Any]:
    """Weeks for the report review queue to clear.

    Inspections finished but unreviewed are findings
    nobody can act on. Reviewer hours divided by hours
    per report is the true completion rate; against
    arrivals it states whether the pile shrinks or is
    a permanent feature with a rota.
    """
    pending = require_count(reports_pending, "reports_pending", max_count=10_000_000, min_count=0)
    arrivals = require_nonnegative(arrivals_per_week, "arrivals_per_week", max_value=100_000.0)
    team = require_fleet(reviewers, "reviewers")
    per_report = require_finite_range(review_hours_each, "review_hours_each", 0.01, 1_000.0)
    hours = require_finite_range(hours_per_week_each, "hours_per_week_each", 0.0, 168.0)
    capacity = team * hours / per_report
    net = capacity - arrivals
    weeks = pending / net if net > 0 else None
    return verdict_result(
        (pending > 0 and net <= 0, "review_queue_never_clears"),
        (weeks is not None and weeks > 13.0, "review_backlog_beyond_a_quarter"),
        (capacity > 0 and arrivals / capacity >= 0.9, "arrivals_nearly_match_review_capacity"),
        ok_state="review_queue_clears",
        review_capacity_per_week=round(capacity, 4),
        net_clearance_per_week=round(net, 4),
        weeks_to_clear=round(weeks, 2) if weeks is not None else None,
    )


def training_competency_pipeline(
    *,
    trainees: int,
    months_to_competent: float,
    attrition_share: float,
    mentors: int,
    trainees_per_mentor_cap: float,
) -> dict[str, Any]:
    """Inspectors the pipeline actually delivers.

    Trainees are not inspectors until competent, and
    attrition plus mentor capacity decide how many
    arrive. Graduates per year against mentor load
    states whether the pipeline is a succession plan
    or a waiting room with coursework.
    """
    cohort = require_count(trainees, "trainees", max_count=100_000, min_count=0)
    months = require_positive(months_to_competent, "months_to_competent", max_value=120.0)
    attrition = require_share(attrition_share, "attrition_share")
    mentor_count = require_count(mentors, "mentors", max_count=100_000, min_count=0)
    cap = require_positive(trainees_per_mentor_cap, "trainees_per_mentor_cap", max_value=100.0)
    graduates = cohort * (1.0 - attrition)
    mentor_load = cohort / mentor_count if mentor_count else None
    return verdict_result(
        (cohort > 0 and mentor_count == 0, "trainees_without_mentors"),
        (mentor_load is not None and mentor_load > cap, "mentor_load_above_cap"),
        (attrition >= 0.3, "attrition_eats_the_pipeline"),
        (months > 24.0, "competency_beyond_two_years"),
        ok_state="training_pipeline_delivers",
        expected_graduates=round(graduates, 2),
        graduates_per_year=round(graduates / (months / 12.0), 2),
        trainees_per_mentor=round(mentor_load, 2) if mentor_load is not None else None,
    )


def equipment_calibration_due(
    *,
    instruments: int,
    calibration_interval_months: float,
    overdue_count: int,
    lab_capacity_per_month: float,
) -> dict[str, Any]:
    """Calibration backlog against laboratory capacity.

    Instruments due each month are the fleet divided
    by interval; lab capacity beyond that clears the
    overdue pile. An uncalibrated instrument does not
    stop being used, it stops being believed — usually
    after the reading that mattered.
    """
    fleet = require_count(instruments, "instruments", max_count=10_000_000)
    interval = require_positive(
        calibration_interval_months, "calibration_interval_months", max_value=120.0
    )
    overdue = require_count(overdue_count, "overdue_count", max_count=10_000_000, min_count=0)
    capacity = require_nonnegative(
        lab_capacity_per_month, "lab_capacity_per_month", max_value=100_000.0
    )
    due_per_month = fleet / interval
    net = capacity - due_per_month
    months_to_clear = overdue / net if net > 0 else None
    return verdict_result(
        (overdue > fleet, "overdue_exceeds_fleet_check_inputs"),
        (overdue > 0 and net <= 0, "calibration_backlog_never_clears"),
        (
            months_to_clear is not None and months_to_clear > 6.0,
            "overdue_instruments_beyond_six_months",
        ),
        (overdue / fleet >= 0.2, "fifth_of_fleet_overdue"),
        ok_state="calibration_keeps_pace",
        due_per_month=round(due_per_month, 4),
        net_clearance_per_month=round(net, 4),
        months_to_clear=round(months_to_clear, 2) if months_to_clear is not None else None,
        overdue_share=round(overdue / fleet, 4),
    )


def overtime_effective_hours(
    *,
    base_hours: float,
    overtime_hours: float,
    overtime_premium_share: float,
    overtime_productivity_share: float,
) -> dict[str, Any]:
    """What overtime hours actually buy after fatigue.

    Overtime is bought at a premium and delivered at a
    discount: tired crews produce less per hour and
    rework more. Effective hours against paid cost
    states the real exchange rate before a possession
    plan leans on it.
    """
    base = require_nonnegative(base_hours, "base_hours", max_value=10_000.0)
    overtime = require_nonnegative(overtime_hours, "overtime_hours", max_value=10_000.0)
    premium = require_share(overtime_premium_share, "overtime_premium_share")
    productivity = require_share(overtime_productivity_share, "overtime_productivity_share")
    effective = base + overtime * productivity
    paid_units = base + overtime * (1.0 + premium)
    return verdict_result(
        (overtime > base * 0.5, "overtime_beyond_half_of_base_hours"),
        (productivity < 0.6, "overtime_productivity_collapsed"),
        (paid_units > effective * 1.25, "paying_quarter_more_than_hours_delivered"),
        ok_state="overtime_exchange_acceptable",
        effective_hours=round(effective, 2),
        paid_hour_units=round(paid_units, 2),
        cost_per_effective_hour=round(paid_units / effective, 4) if effective else None,
    )


def shift_coverage_staffing(
    *,
    posts: int,
    hours_per_day: float,
    days_per_week: int,
    shift_hours: float,
    relief_share: float,
) -> dict[str, Any]:
    """Staff needed to keep posts covered around the clock.

    A post covered twenty-four hours needs more than
    three people once weekends, leave, and sickness
    enter. Required full-time equivalents with relief
    stated stops rosters that work only in weeks when
    nobody is ill.
    """
    post_count = require_count(posts, "posts", max_count=10_000)
    hours = require_finite_range(hours_per_day, "hours_per_day", 0.0, 24.0)
    days = require_count(days_per_week, "days_per_week", max_count=7)
    shift = require_positive(shift_hours, "shift_hours", max_value=24.0)
    relief = require_share(relief_share, "relief_share")
    weekly_post_hours = post_count * hours * days
    fte = weekly_post_hours / (shift * 5.0) * (1.0 + relief)
    return verdict_result(
        (relief < 0.1, "relief_allowance_too_thin_for_leave"),
        (shift > 12.0, "shifts_beyond_twelve_hours"),
        (fte > post_count * 5.0, "coverage_needs_five_staff_per_post"),
        ok_state="coverage_staffing_workable",
        weekly_post_hours=round(weekly_post_hours, 2),
        required_fte=round(fte, 2),
        shifts_per_week=round(weekly_post_hours / shift, 2),
    )


def absenteeism_cover(
    *,
    staff: int,
    absence_share: float,
    minimum_staff: int,
) -> dict[str, Any]:
    """Expected available staff against the safe minimum.

    Rosters built on headcount fail on the first flu
    week. Expected availability after absence, and the
    shortfall against minimum safe staffing, state the
    cover a programme must buy before it promises
    dates.
    """
    headcount = require_fleet(staff, "staff")
    absence = require_share(absence_share, "absence_share")
    minimum = require_count(minimum_staff, "minimum_staff", max_count=100_000, min_count=0)
    available = headcount * (1.0 - absence)
    shortfall = max(minimum - available, 0.0)
    return verdict_result(
        (available < minimum, "expected_availability_below_minimum"),
        (absence >= 0.15, "absence_rate_high"),
        (available < minimum * 1.1, "cover_margin_thin"),
        ok_state="cover_adequate",
        expected_available=round(available, 2),
        shortfall_staff=round(shortfall, 2),
        required_headcount=(math.ceil(minimum / (1.0 - absence)) if absence < 1.0 else None),
    )


def meeting_load_cost(
    *,
    people: int,
    hours_per_week: float,
    weeks: int,
    hourly_cost_cents: int,
) -> dict[str, Any]:
    """Person-hours a recurring meeting consumes.

    A two-hour weekly meeting of eight is a full-time
    job in aggregate. Person-hours and their cost state
    what coordination actually charges the programme,
    so attendance lists get edited with evidence.
    """
    attendees = require_fleet(people, "people")
    hours = require_nonnegative(hours_per_week, "hours_per_week", max_value=168.0)
    term = require_count(weeks, "weeks", max_count=520)
    rate = require_cents(hourly_cost_cents, "hourly_cost_cents")
    person_hours = attendees * hours * term
    return verdict_result(
        (person_hours >= 2000, "meeting_consumes_a_staff_year"),
        (attendees >= 12, "attendance_list_too_wide"),
        (hours >= 4.0, "weekly_meeting_hours_excessive"),
        ok_state="meeting_load_workable",
        person_hours=round(person_hours, 2),
        total_cost_cents=round(person_hours * rate),
        full_time_equivalent_years=round(person_hours / 1800.0, 3),
    )


def span_of_control_layers(
    *,
    staff: int,
    span: int,
) -> dict[str, Any]:
    """Management layers a headcount and span imply.

    Every layer taxes communication and slows decisions.
    Layers and manager count from staff and span state
    the overhead a structure carries before anyone
    argues about titles.
    """
    headcount = require_count(staff, "staff", max_count=10_000_000)
    reports = require_count(span, "span", max_count=1000, min_count=2)
    layers = 0
    covered = 1
    while covered < headcount:
        covered *= reports
        layers += 1
    managers = sum(math.ceil(headcount / reports**level) for level in range(1, layers + 1))
    return verdict_result(
        (layers >= 5, "five_or_more_management_layers"),
        (reports >= 12, "span_wide_for_close_supervision"),
        (reports <= 3, "span_narrow_overhead_heavy"),
        ok_state="structure_proportionate",
        layers=layers,
        managers_estimate=managers,
        manager_share=round(managers / headcount, 4),
    )


def onboarding_ramp_cost(
    *,
    new_hires: int,
    weeks_to_full: int,
    starting_productivity_share: float,
    hours_per_week: float,
    hourly_cost_cents: int,
) -> dict[str, Any]:
    """Productivity lost while new inspectors ramp up.

    A hire is not a full inspector on day one. Lost
    hours over a linear ramp, priced, state what
    turnover really costs beyond recruitment fees.
    """
    hires = require_fleet(new_hires, "new_hires")
    weeks = require_count(weeks_to_full, "weeks_to_full", max_count=520)
    start = require_share(starting_productivity_share, "starting_productivity_share")
    hours = require_nonnegative(hours_per_week, "hours_per_week", max_value=168.0)
    rate = require_cents(hourly_cost_cents, "hourly_cost_cents")
    average_productivity = (start + 1.0) / 2.0
    lost_hours = hires * weeks * hours * (1.0 - average_productivity)
    return verdict_result(
        (weeks >= 26, "ramp_over_half_a_year"),
        (start < 0.3, "starting_productivity_very_low"),
        ok_state="ramp_cost_workable",
        average_productivity_share=round(average_productivity, 4),
        lost_hours=round(lost_hours, 2),
        lost_cost_cents=round(lost_hours * rate),
    )


def workload_levelling(
    *,
    total_work_weeks: float,
    weeks: int,
    peak_demand_staff: int,
    available_staff: int,
) -> dict[str, Any]:
    """Peak demand against levelled staffing.

    Programmes staffed for the peak idle in the trough;
    staffed for the average miss the peak. Peak-to-mean
    ratio states how much levelling, overtime, or
    deferral the shape of work demands.
    """
    work = require_nonnegative(total_work_weeks, "total_work_weeks", max_value=1e9)
    term = require_weeks(weeks, "weeks")
    peak = require_population(peak_demand_staff, "peak_demand_staff")
    available = require_population(available_staff, "available_staff")
    average = work / term
    return verdict_result(
        (peak > available, "peak_demand_exceeds_available_staff"),
        (average > available, "even_average_demand_exceeds_staff"),
        (peak >= average * 1.5 and average > 0, "peak_half_again_the_average"),
        ok_state="workload_shape_workable",
        average_staff=round(average, 2),
        peak_to_average_ratio=round(peak / average, 4) if average else None,
        shortfall_at_peak=max(peak - available, 0),
    )


def handover_risk(
    *,
    key_people: int,
    documented_share: float,
    notice_weeks: int,
    handover_weeks_needed: int,
) -> dict[str, Any]:
    """Knowledge exposure when key people leave.

    Undocumented knowledge in few heads is a programme
    risk with a notice period attached. Exposure share
    and handover shortfall state whether departure is
    an inconvenience or an amnesia event.
    """
    people = require_fleet(key_people, "key_people")
    documented = require_share(documented_share, "documented_share")
    notice = require_count(notice_weeks, "notice_weeks", max_count=520, min_count=0)
    needed = require_count(handover_weeks_needed, "handover_weeks_needed", max_count=520)
    exposure = (1.0 - documented) / people
    return verdict_result(
        (people == 1 and documented < 0.5, "single_point_of_knowledge_failure"),
        (notice < needed, "notice_shorter_than_handover_needs"),
        (documented < 0.4, "most_knowledge_undocumented"),
        ok_state="handover_risk_workable",
        exposure_per_person_share=round(exposure, 4),
        handover_shortfall_weeks=max(needed - notice, 0),
    )


def succession_coverage(
    *,
    critical_roles: int,
    roles_with_successor: int,
    ready_now_share: float,
) -> dict[str, Any]:
    """Succession cover for critical programme roles.

    Roles without a named successor are single
    points of failure wearing job titles. Coverage
    and ready-now share state whether departure
    is a transition or a vacancy crisis.
    """
    roles = require_fleet(critical_roles, "critical_roles")
    covered = require_count(
        roles_with_successor, "roles_with_successor", max_count=100_000, min_count=0
    )
    require_below(covered, "roles_with_successor", roles, "critical_roles", allow_equal=True)
    ready = require_share(ready_now_share, "ready_now_share")
    coverage = covered / roles
    return verdict_result(
        (coverage < 0.5, "most_critical_roles_uncovered"),
        (ready < 0.4, "successors_named_but_not_ready"),
        ok_state="succession_coverage_workable",
        coverage_share=round(coverage, 4),
        uncovered_roles=roles - covered,
        ready_now_roles=round(covered * ready),
    )


def escalation_path(
    *,
    levels: int,
    days_per_level: float,
    decision_deadline_days: int,
) -> dict[str, Any]:
    """Escalation latency against decision deadline.

    Each approval level adds queue time; a path
    longer than the deadline guarantees late
    decisions. Total latency states whether
    delegation, not diligence, is the fix.
    """
    tiers = require_count(levels, "levels", max_count=100)
    per_level = require_positive(days_per_level, "days_per_level", max_value=365.0)
    deadline = require_days(decision_deadline_days, "decision_deadline_days")
    latency = tiers * per_level
    return verdict_result(
        (latency > deadline, "escalation_exceeds_deadline"),
        (tiers >= 5, "deep_escalation_path"),
        ok_state="escalation_within_deadline",
        total_latency_days=round(latency, 2),
        slack_days=round(deadline - latency, 2),
    )


def decision_latency_cost(
    *,
    decisions_waiting: int,
    average_wait_days: float,
    daily_delay_cost_cents: int,
) -> dict[str, Any]:
    """Cost of decisions sitting in queues.

    Waiting decisions stall work that cannot
    start. Queue size times wait times daily
    cost states what slow governance charges
    the programme each month.
    """
    waiting = require_count(
        decisions_waiting, "decisions_waiting", max_count=1_000_000, min_count=0
    )
    wait = require_nonnegative(average_wait_days, "average_wait_days", max_value=36_500.0)
    daily = require_cents(daily_delay_cost_cents, "daily_delay_cost_cents")
    total = waiting * wait * daily
    return verdict_result(
        (wait >= 30.0, "decisions_wait_a_month"),
        (waiting >= 20, "decision_queue_long"),
        ok_state="decision_latency_workable",
        total_delay_cost_cents=round(total),
        decision_days_waiting=round(waiting * wait, 2),
    )


def rework_rate(
    *,
    work_packages: int,
    packages_reworked: int,
    rework_cost_share: float,
) -> dict[str, Any]:
    """Share of work done twice and its cost.

    Rework is the tax on unclear requirements
    and rushed starts. Package share times cost
    share states the programme-level drag.
    """
    packages = require_population(work_packages, "work_packages")
    reworked = require_count(
        packages_reworked, "packages_reworked", max_count=1_000_000, min_count=0
    )
    require_below(reworked, "packages_reworked", packages, "work_packages", allow_equal=True)
    cost_share = require_share(rework_cost_share, "rework_cost_share")
    rate = reworked / packages
    return verdict_result(
        (rate >= 0.25, "quarter_of_work_reworked"),
        (rate * cost_share >= 0.05, "rework_drag_five_percent"),
        ok_state="rework_rate_workable",
        rework_share=round(rate, 4),
        programme_drag_share=round(rate * cost_share, 4),
    )


def scope_freeze_breaches(
    *,
    changes_after_freeze: int,
    freeze_months: int,
    scope_items: int,
) -> dict[str, Any]:
    """Changes after scope freeze against scope size.

    A freeze breached monthly is a suggestion.
    Breach rate against scope states whether
    governance or estimating is leaking.
    """
    changes = require_count(
        changes_after_freeze, "changes_after_freeze", max_count=1_000_000, min_count=0
    )
    months = require_months(freeze_months, "freeze_months")
    items = require_count(scope_items, "scope_items", max_count=10_000_000)
    monthly = changes / months
    return verdict_result(
        (changes >= items * 0.2, "fifth_of_scope_changed_after_freeze"),
        (monthly >= 4.0, "weekly_freeze_breaches"),
        ok_state="freeze_holding",
        breaches_per_month=round(monthly, 4),
        changed_share=round(changes / items, 4),
    )


def benefits_realisation(
    *,
    promised_benefit_cents: int,
    realised_benefit_cents: int,
    years_since_delivery: float,
    benefit_horizon_years: float,
) -> dict[str, Any]:
    """Realised benefits against promise and time.

    Benefits claimed at approval and never
    audited inflate every business case.
    Realisation pace against horizon states
    whether the promise is tracking.
    """
    promised = require_cents(promised_benefit_cents, "promised_benefit_cents", allow_zero=False)
    realised = require_cents(realised_benefit_cents, "realised_benefit_cents")
    elapsed = require_positive(years_since_delivery, "years_since_delivery", max_value=100.0)
    horizon = require_positive(benefit_horizon_years, "benefit_horizon_years", max_value=100.0)
    require_below(
        elapsed, "years_since_delivery", horizon, "benefit_horizon_years", allow_equal=True
    )
    realised_share = realised / promised
    time_share = elapsed / horizon
    return verdict_result(
        (realised_share < time_share * 0.5, "benefits_far_behind_promise"),
        (realised_share >= 1.0, "benefits_fully_realised"),
        ok_state="benefits_tracking",
        realised_share=round(realised_share, 4),
        time_share=round(time_share, 4),
    )


def stakeholder_alignment(
    *,
    stakeholders: int,
    aligned: int,
    blocking: int,
) -> dict[str, Any]:
    """Aligned and blocking stakeholders.

    Programmes stall on blockers, not averages.
    Blocking count against alignment share
    states where engagement effort belongs.
    """
    total = require_population(stakeholders, "stakeholders")
    support = require_count(aligned, "aligned", max_count=1_000_000, min_count=0)
    require_below(support, "aligned", total, "stakeholders", allow_equal=True)
    blockers = require_count(blocking, "blocking", max_count=1_000_000, min_count=0)
    require_below(blockers, "blocking", total, "stakeholders", allow_equal=True)
    return verdict_result(
        (blockers >= 3, "multiple_blocking_stakeholders"),
        (support / total < 0.5, "minority_aligned"),
        ok_state="alignment_workable",
        aligned_share=round(support / total, 4),
        blocking_share=round(blockers / total, 4),
    )


def assurance_findings(
    *,
    findings_total: int,
    findings_closed: int,
    overdue_findings: int,
) -> dict[str, Any]:
    """Assurance finding closure and overdue share.

    Findings raised and never closed are
    assurance theatre. Closure pace and
    overdue count state the reality.
    """
    total = require_population(findings_total, "findings_total")
    closed = require_count(findings_closed, "findings_closed", max_count=1_000_000, min_count=0)
    require_below(closed, "findings_closed", total, "findings_total", allow_equal=True)
    overdue = require_count(overdue_findings, "overdue_findings", max_count=1_000_000, min_count=0)
    require_below(overdue, "overdue_findings", total - closed, "open findings", allow_equal=True)
    return verdict_result(
        (overdue >= 10, "overdue_findings_piling_up"),
        (closed / total < 0.5, "most_findings_open"),
        ok_state="findings_closing",
        closure_share=round(closed / total, 4),
        open_findings=total - closed,
    )


def gateway_readiness(
    *,
    criteria_total: int,
    criteria_met: int,
    critical_criteria_unmet: int,
) -> dict[str, Any]:
    """Gateway criteria met against critical gaps.

    A gateway passed with critical criteria
    unmet is a waiver, not a pass. Met share
    and critical gaps state which.
    """
    total = require_population(criteria_total, "criteria_total")
    met = require_count(criteria_met, "criteria_met", max_count=1_000_000, min_count=0)
    require_below(met, "criteria_met", total, "criteria_total", allow_equal=True)
    critical = require_count(
        critical_criteria_unmet, "critical_criteria_unmet", max_count=1_000_000, min_count=0
    )
    return verdict_result(
        (critical > 0, "critical_criteria_unmet"),
        (met / total < 0.8, "gateway_not_ready"),
        ok_state="gateway_ready",
        met_share=round(met / total, 4),
        unmet_criteria=total - met,
    )


def dependency_health(
    *,
    dependencies: int,
    dependencies_late: int,
    dependencies_without_owner: int,
) -> dict[str, Any]:
    """Late and unowned programme dependencies.

    Dependencies without owners are hopes.
    Late share and unowned count state
    whether the dependency register is managed.
    """
    total = require_population(dependencies, "dependencies")
    late = require_count(dependencies_late, "dependencies_late", max_count=1_000_000, min_count=0)
    require_below(late, "dependencies_late", total, "dependencies", allow_equal=True)
    unowned = require_count(
        dependencies_without_owner, "dependencies_without_owner", max_count=1_000_000, min_count=0
    )
    require_below(unowned, "dependencies_without_owner", total, "dependencies", allow_equal=True)
    return verdict_result(
        (unowned >= 5, "unowned_dependencies_piling_up"),
        (late / total >= 0.25, "quarter_of_dependencies_late"),
        ok_state="dependencies_managed",
        late_share=round(late / total, 4),
        unowned_share=round(unowned / total, 4),
    )


def mobilisation_curve(
    *,
    peak_workforce: int,
    weeks_to_peak: int,
    total_weeks: int,
) -> dict[str, Any]:
    """Workforce ramp against programme length.

    Peaking late leaves no plateau to produce
    in. Ramp share states whether mobilisation
    eats the programme.
    """
    peak = require_population(peak_workforce, "peak_workforce")
    ramp = require_weeks(weeks_to_peak, "weeks_to_peak")
    total = require_weeks(total_weeks, "total_weeks")
    require_below(ramp, "weeks_to_peak", total, "total_weeks", allow_equal=True)
    return verdict_result(
        (ramp / total >= 0.5, "half_programme_spent_mobilising"),
        (ramp / total >= 0.25, "slow_mobilisation_ramp"),
        ok_state="mobilisation_prompt",
        ramp_share=round(ramp / total, 4),
        plateau_weeks=total - ramp,
        peak_workforce=peak,
    )


def demobilisation_tail(
    *,
    tail_weeks: int,
    total_weeks: int,
    tail_cost_cents: int,
) -> dict[str, Any]:
    """Demobilisation tail against programme length.

    Long tails burn preliminaries after the
    work is done. Tail share and cost state
    the drag.
    """
    tail = require_weeks(tail_weeks, "tail_weeks")
    total = require_weeks(total_weeks, "total_weeks")
    require_below(tail, "tail_weeks", total, "total_weeks", allow_equal=True)
    cost = require_cents(tail_cost_cents, "tail_cost_cents")
    return verdict_result(
        (tail / total >= 0.2, "long_demobilisation_tail"),
        (tail / total >= 0.1, "noticeable_demobilisation_tail"),
        ok_state="tail_tight",
        tail_share=round(tail / total, 4),
        weekly_tail_cost_cents=round(cost / tail),
    )


def shift_pattern_fatigue(
    *,
    shift_hours: float,
    consecutive_shifts: int,
    rest_days_between_blocks: int,
) -> dict[str, Any]:
    """Shift length and block fatigue exposure.

    Long shifts in long blocks accumulate
    fatigue accidents. Exposure hours state
    the load before rest.
    """
    hours = require_positive(shift_hours, "shift_hours", max_value=24.0)
    shifts = require_count(consecutive_shifts, "consecutive_shifts", max_count=365)
    rest = require_count(
        rest_days_between_blocks, "rest_days_between_blocks", max_count=365, min_count=0
    )
    exposure = hours * shifts
    return verdict_result(
        (exposure >= 84.0, "fatigue_exposure_high"),
        (hours >= 12.0 and rest < 2, "long_shifts_short_rest"),
        ok_state="shift_pattern_sustainable",
        exposure_hours=round(exposure, 4),
        weekly_hours=round(hours * min(shifts, 7), 4),
    )


def night_work_share(
    *,
    night_hours: float,
    total_hours: float,
    night_premium_share: float,
) -> dict[str, Any]:
    """Night work share and premium burden.

    Night possessions cost premiums and
    fatigue. Share and uplift state the price
    of working dark.
    """
    night = require_nonnegative(night_hours, "night_hours", max_value=1e9)
    total = require_positive(total_hours, "total_hours", max_value=1e9)
    require_below(night, "night_hours", total, "total_hours", allow_equal=True)
    premium = require_share(night_premium_share, "night_premium_share")
    share = night / total
    return verdict_result(
        (share >= 0.5, "half_work_at_night"),
        (share >= 0.25, "quarter_work_at_night"),
        ok_state="night_work_limited",
        night_share=round(share, 4),
        cost_uplift_share=round(share * premium, 4),
    )


def toolbox_talk_coverage(
    *,
    talks_held: int,
    talks_planned: int,
    attendance_share: float,
) -> dict[str, Any]:
    """Toolbox talk delivery and attendance.

    Safety talks undelivered or unattended
    protect nobody. Delivery and attendance
    state real coverage.
    """
    held = require_count(talks_held, "talks_held", max_count=1_000_000, min_count=0)
    planned = require_population(talks_planned, "talks_planned")
    attendance = require_share(attendance_share, "attendance_share")
    delivery = held / planned
    return verdict_result(
        (delivery < 0.8, "toolbox_talks_missing"),
        (attendance < 0.8, "toolbox_attendance_low"),
        ok_state="toolbox_coverage_good",
        delivery_share=round(delivery, 4),
        effective_coverage=round(delivery * attendance, 4),
    )


def near_miss_reporting(
    *,
    near_misses: int,
    incidents: int,
    workforce: int,
) -> dict[str, Any]:
    """Near-miss reports against incidents.

    Healthy sites report many near misses per
    incident. Ratio states whether reporting
    culture sees danger early.
    """
    misses = require_count(near_misses, "near_misses", max_count=1_000_000, min_count=0)
    events = require_count(incidents, "incidents", max_count=1_000_000, min_count=0)
    people = require_fleet(workforce, "workforce")
    ratio = misses / events if events else None
    return verdict_result(
        (misses == 0, "no_near_misses_reported"),
        (ratio is not None and ratio < 5.0, "near_miss_reporting_thin"),
        ok_state="near_miss_culture_healthy",
        misses_per_incident=round(ratio, 4) if ratio is not None else None,
        reports_per_worker=round(misses / people, 4),
    )
