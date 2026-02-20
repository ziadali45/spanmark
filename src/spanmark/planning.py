"""Forward planning: budget burn, closure calendar, due digest."""

from __future__ import annotations

import calendar
import math
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from spanmark import budgets, inspections, ratings
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_below,
    require_cents,
    require_count,
    require_days,
    require_fleet,
    require_horizon_years,
    require_nonnegative,
    require_percent,
    require_population,
    require_positive,
    require_share,
    require_weeks,
    require_whole,
    require_window,
    verdict_result,
)


def _burn_fields(utilisation_pct: float, elapsed_pct: float) -> dict[str, Any]:
    """Burn ratio against the elapsed share of the fiscal year."""
    burn_ratio = round(utilisation_pct / elapsed_pct, 3) if elapsed_pct else None
    return verdict_result(
        (burn_ratio is not None and burn_ratio > 1.0, "budget_burning_over_pace"),
        ok_state="budget_on_pace",
        elapsed_pct=elapsed_pct,
        burn_ratio=burn_ratio,
        over_pace=bool(burn_ratio and burn_ratio > 1.0),
    )


def budget_burn(store: Store, *, fiscal_year: int, as_of: str) -> list[dict[str, Any]]:
    """Utilisation against the share of the fiscal year elapsed.

    A budget 80% spent in March is a different problem from one 80%
    spent in November; burn ratio makes that comparison explicit.
    """
    day = parse_date(as_of, "as_of")
    if day.year != fiscal_year:
        raise ValidationError("as_of must fall inside the fiscal year")
    days_in_year = 366 if calendar.isleap(fiscal_year) else 365
    elapsed_pct = round(100.0 * day.timetuple().tm_yday / days_in_year, 2)
    rows = budgets.budget_utilisation(store, fiscal_year=fiscal_year)
    for row in rows:
        row.update(_burn_fields(float(row["utilisation_pct"]), elapsed_pct))
    return rows


def spend_projection(
    *,
    allocated_cents: int,
    spent_cents: int,
    committed_cents: int,
    elapsed_pct: float,
) -> dict[str, Any]:
    """Year-end spend if the current burn pace simply continues.

    Burn ratio compares spend with the calendar; projection
    turns that pace into money. Committed-but-unspent orders
    are already spoken for, so the monthly allowance left
    is what remains after them, spread over the months the
    elapsed share says are still to run.
    """
    allocated = require_cents(allocated_cents, "allocated_cents", allow_zero=False)
    spent = require_cents(spent_cents, "spent_cents")
    committed = require_cents(committed_cents, "committed_cents")
    elapsed = require_percent(elapsed_pct, "elapsed_pct")
    utilisation_pct = 100.0 * spent / allocated
    projected = round(spent * 100.0 / elapsed) if elapsed else spent
    uncommitted = allocated - spent - committed
    months_remaining = 12.0 * (1.0 - elapsed / 100.0)
    monthly = round(uncommitted / months_remaining) if months_remaining else 0
    return verdict_result(
        (projected > allocated * 1.05, "overspend_projected_at_current_pace"),
        (uncommitted < 0, "commitments_already_exceed_allocation"),
        (projected < allocated * 0.8, "underspend_projected_at_current_pace"),
        ok_state="spending_on_pace_for_allocation",
        utilisation_pct=round(utilisation_pct, 2),
        projected_year_end_cents=projected,
        uncommitted_cents=uncommitted,
        months_remaining=round(months_remaining, 2),
        monthly_allowance_cents=monthly,
    )


def closure_calendar(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT c.id, b.code AS bridge_code, b.route, c.kind,
               c.starts_on, c.ends_on, c.status, c.reason,
               CAST(julianday(c.ends_on) - julianday(c.starts_on) + 1 AS INTEGER)
                   AS days
        FROM closures c JOIN bridges b ON b.id = c.bridge_id
        WHERE c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        ORDER BY c.starts_on, b.code
        """,
        (ends.isoformat(), starts.isoformat()),
    )


def route_closure_days(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    """Planned closure-days per route in a window, clipped to it."""
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT b.route, COUNT(*) AS closures,
               SUM(CAST(julianday(MIN(c.ends_on, ?))
                        - julianday(MAX(c.starts_on, ?)) + 1 AS INTEGER))
                   AS closure_days
        FROM closures c JOIN bridges b ON b.id = c.bridge_id
        WHERE c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        GROUP BY b.route
        ORDER BY closure_days DESC, b.route
        """,
        (ends.isoformat(), starts.isoformat(), ends.isoformat(), starts.isoformat()),
    )


def due_digest(store: Store, *, as_of: str, horizon_days: int = 90) -> dict[str, Any]:
    """Everything falling due inside the horizon, in one answer."""
    horizon_days = require_count(horizon_days, "horizon_days", max_count=730, min_count=0)
    day = parse_date(as_of, "as_of")
    horizon = (day + timedelta(days=horizon_days)).isoformat()
    overdue = inspections.overdue_inspections(store, as_of=day.isoformat())
    upcoming = store.fetch_all(
        """
        SELECT i.id, b.code AS bridge_code, i.kind, i.due_on, i.inspector
        FROM inspections i JOIN bridges b ON b.id = i.bridge_id
        WHERE i.status IN ('scheduled', 'in_progress')
          AND i.due_on >= ? AND i.due_on <= ?
        ORDER BY i.due_on, i.id
        """,
        (day.isoformat(), horizon),
    )
    expiring = ratings.expiring_ratings(store, as_of=day.isoformat(), within_days=horizon_days)
    insurance = store.fetch_all(
        """
        SELECT id, code, name, insurance_expiry FROM contractors
        WHERE active = 1 AND insurance_expiry >= ? AND insurance_expiry <= ?
        ORDER BY insurance_expiry, code
        """,
        (day.isoformat(), horizon),
    )
    attention = len(overdue) + len(expiring) + len(insurance)
    return verdict_result(
        (bool(attention), "items_need_attention"),
        ok_state="nothing_due_needs_attention",
        as_of=day.isoformat(),
        horizon_days=horizon_days,
        overdue_inspections=overdue,
        upcoming_inspections=upcoming,
        expiring_ratings=expiring,
        expiring_insurance=insurance,
        attention_count=attention,
    )


def costed_by_year(
    items: list[dict[str, Any]], due_key: str, cents_key: str
) -> tuple[int, dict[str, int]]:
    """Total and per-due-year cost of a renewal programme.

    Bearings, coatings, and later component registers all present
    the same shape: items with a due date and a planning cost,
    grouped by the year the money falls in.
    """
    by_year: dict[str, int] = {}
    for item in items:
        year = str(item[due_key])[:4]
        by_year[year] = by_year.get(year, 0) + int(item[cents_key])
    return sum(by_year.values()), dict(sorted(by_year.items()))


def programme_summary(
    as_of: str,
    horizon_years: int,
    due_key: str,
    due: list[dict[str, Any]],
    total_cents: int,
    by_year_cents: dict[str, int],
) -> dict[str, Any]:
    """Renewal programme answer shape shared by component registers.

    Each register names its own due count (bearings, zones,
    systems) but the horizon, money, and item list mean the same
    thing in every programme, so they are assembled once here.
    """
    return verdict_result(
        (bool(due), "renewals_due_in_horizon"),
        ok_state="nothing_due_in_horizon",
        as_of=as_of,
        horizon_years=horizon_years,
        **{due_key: len(due)},
        total_cents=total_cents,
        by_year_cents=by_year_cents,
        items=due,
    )


def due_programme(
    assessed: list[dict[str, Any]],
    *,
    as_of: str,
    horizon_years: int,
    remaining_key: str,
    due_key: str,
    cents_key: str,
    summary_key: str,
    failed_states: tuple[str, ...] = (),
    sort_key: str = "bridge_code",
) -> dict[str, Any]:
    """Programme from assessed rows carrying remaining days.

    Some registers assess every row first and only then ask
    which fall due inside the horizon; that filter, sort, and
    costing is identical wherever it appears, so it lives here
    and each register states only its vocabulary. A failed
    state enters at once whatever its remaining days say.
    """
    horizon_years = require_horizon_years(horizon_years)
    due = [
        row
        for row in assessed
        if row["state"] in failed_states or int(row[remaining_key]) <= horizon_years * 366
    ]
    due.sort(key=lambda row: (str(row[due_key]), row[sort_key]))
    total, by_year = costed_by_year(due, due_key, cents_key)
    return programme_summary(as_of, horizon_years, summary_key, due, total, by_year)


def register_programme(
    rows: list[dict[str, Any]],
    *,
    as_of: str,
    horizon_years: int,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    failed_states: tuple[str, ...],
    start_field: str,
    life_field: str,
    due_key: str,
    cents_key: str,
    cost_cents: Callable[[dict[str, Any]], int],
    id_key: str,
    summary_key: str,
) -> dict[str, Any]:
    """Renewal programme for one component register, costed by year.

    An entry enters when its design life runs out inside the
    horizon, or at once when its latest assessment already shows
    a failed state: failed components do not wait for their
    birthday, so that money lands in the current year. The
    register supplies its assessment, its failed states, and how
    one renewal is priced; the horizon arithmetic is shared.
    """
    horizon_years = require_horizon_years(horizon_years)
    horizon_end = life_due_on(as_of, "as_of", horizon_years)
    items: list[dict[str, Any]] = []
    for row in rows:
        assessed = assess(row, as_of)
        life_due = life_due_on(str(row[start_field]), start_field, int(row[life_field]))
        failed = assessed["state"] in failed_states
        if not failed and life_due > horizon_end:
            continue
        assessed[due_key] = as_of if failed else life_due
        assessed[cents_key] = cost_cents(row)
        items.append(assessed)
    items.sort(key=lambda item: (str(item[due_key]), int(item[id_key])))
    total, by_year = costed_by_year(items, due_key, cents_key)
    return programme_summary(as_of, horizon_years, summary_key, items, total, by_year)


def renewal_programme_for(
    store: Store,
    latest_sql: str,
    *,
    as_of: str,
    horizon_years: int,
    assess: Callable[[dict[str, Any], str], dict[str, Any]],
    failed_states: tuple[str, ...],
    due_key: str,
    cents_key: str,
    cost_field: str,
    id_key: str,
    summary_key: str,
    start_field: str = "installed_on",
) -> dict[str, Any]:
    """Renewal programme for a register priced by a stored cost field.

    Most registers carry their renewal price on the row and age
    from installation over a stated design life; only the failed
    states and answer vocabulary differ, so those are the only
    things each register states at its programme call site.
    """
    return register_programme(
        store.fetch_all(latest_sql, (None, None)),
        as_of=as_of,
        horizon_years=horizon_years,
        assess=assess,
        failed_states=failed_states,
        start_field=start_field,
        life_field="design_life_years",
        due_key=due_key,
        cents_key=cents_key,
        cost_cents=lambda row: int(row[cost_field]),
        id_key=id_key,
        summary_key=summary_key,
    )


def programme_smoothness(
    *,
    peak_year_cents: int,
    total_programme_cents: int,
    programme_years: int,
    annual_budget_cents: int,
) -> dict[str, Any]:
    """Whether renewal demand arrives evenly or in a spike.

    Components installed together fall due together, so a
    bridge stock built in one decade presents its renewal
    bill in one decade too. The peak year against the mean
    year states the spike, and the peak against the annual
    budget states whether smoothing is a preference or a
    necessity: work pulled forward into quiet years costs
    a little remaining life, while work pushed out of a
    spike year costs condition. Where the peak exceeds the
    budget, some of that year's renewals are already late
    by arithmetic, whatever the programme document says,
    and the amount that must move is the figure planning
    should argue about.
    """
    peak = require_cents(peak_year_cents, "peak_year_cents")
    total = require_cents(total_programme_cents, "total_programme_cents")
    years = require_count(programme_years, "programme_years", max_count=100)
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    mean_year = total / years if years else 0.0
    spike_ratio = peak / mean_year if mean_year else 0.0
    excess_over_budget = max(0, peak - budget)
    return verdict_result(
        (peak > budget, "peak_year_exceeds_annual_budget"),
        (spike_ratio >= 2.0, "renewal_spike_needs_smoothing"),
        (spike_ratio >= 1.5, "renewal_demand_uneven"),
        ok_state="renewal_demand_smooth",
        mean_year_cents=round(mean_year),
        peak_year_cents=peak,
        spike_ratio=round(spike_ratio, 3),
        peak_share_of_programme=round(peak / total, 4) if total else 0.0,
        excess_over_budget_cents=excess_over_budget,
    )


def calendar_collision(
    *,
    closures_planned: int,
    overlapping_pairs: int,
    same_route_overlaps: int,
    detour_route_closures: int,
    window_days: int,
) -> dict[str, Any]:
    """Whether planned closures collide on the network.

    Each closure is planned against its own bridge, and
    each is reasonable alone. The network failure is
    combinatorial: two crossings closed the same week,
    or a bridge closed while its signed detour crosses
    another closed bridge, turns two maintenance windows
    into a severed route. Overlap pairs count the raw
    collisions, same-route overlaps weight the ones
    traffic cannot route around by staying on its road,
    and detour closures are the unforgivable class,
    because the detour was the promise made to drivers
    when the first closure was approved. Density over
    the window separates a busy season, which staffing
    can absorb, from a pile-up, which only rescheduling
    can fix.
    """
    planned = require_count(closures_planned, "closures_planned", max_count=100_000, min_count=0)
    overlaps = require_count(overlapping_pairs, "overlapping_pairs", max_count=100_000, min_count=0)
    same_route = require_count(
        same_route_overlaps, "same_route_overlaps", max_count=100_000, min_count=0
    )
    detour = require_count(
        detour_route_closures, "detour_route_closures", max_count=100_000, min_count=0
    )
    window = require_count(window_days, "window_days", max_count=3_650)
    density = planned / window if window else 0.0
    return verdict_result(
        (detour > 0, "detour_route_itself_closed_reschedule"),
        (same_route > 0, "same_route_closures_overlap"),
        (overlaps >= 5, "closure_calendar_piled_up"),
        (overlaps > 0, "closures_overlap_manageable"),
        ok_state="closure_calendar_clear",
        closures_planned=planned,
        overlapping_pairs=overlaps,
        closures_per_week=round(density * 7.0, 2),
    )


def programme_credibility(
    *,
    programme_years: int,
    years_funded_share: float,
    projects_with_design_share: float,
    projects_slipped_last_year_share: float,
    contingency_share: float,
) -> dict[str, Any]:
    """Whether a multi-year programme is a plan or a wish.

    A programme whose later years are unfunded is a
    first year with appendices, and contractors price
    that uncertainty into every bid. Design maturity
    states whether the projects in the programme are
    buildable or merely named; last year's slippage
    states the programme's demonstrated relationship
    with its own dates. Contingency below the slippage
    rate is the arithmetic signature of a programme
    that will be re-announced rather than delivered.
    """
    years = require_whole(programme_years, "programme_years", max_value=100.0, min_value=1.0)
    funded = require_share(years_funded_share, "years_funded_share")
    designed = require_share(projects_with_design_share, "projects_with_design_share")
    slipped = require_share(projects_slipped_last_year_share, "projects_slipped_last_year_share")
    contingency = require_share(contingency_share, "contingency_share")
    return verdict_result(
        (funded < 0.5 and years >= 3, "later_years_unfunded_wish_not_plan"),
        (designed < 0.4, "projects_named_not_designed"),
        (
            slipped >= 0.4 and contingency < slipped / 2.0,
            "contingency_below_demonstrated_slippage",
        ),
        (funded >= 0.9 and designed >= 0.8, "programme_credible"),
        ok_state="programme_partially_credible",
        programme_years=int(years),
        years_funded_share=funded,
        projects_with_design_share=designed,
        slipped_share=slipped,
    )


def plan_dependency_risk(
    *,
    projects_total: int,
    projects_with_predecessors: int,
    longest_dependency_chain: int,
    critical_path_slack_days: float,
    shared_resource_projects: int,
) -> dict[str, Any]:
    """Whether a programme is a plan or a pile of projects.

    Dependencies convert individual slippage into
    programme slippage. Chain length states how many
    projects must all go right in sequence; slack on
    the critical path states the forgiveness left;
    shared-resource projects state the contention no
    dependency arrow draws — the same crew promised
    to three sites in one month.
    """
    total = require_whole(projects_total, "projects_total", max_value=1_000_000.0, min_value=1.0)
    with_predecessors = require_whole(
        projects_with_predecessors, "projects_with_predecessors", max_value=1_000_000.0
    )
    chain = require_whole(longest_dependency_chain, "longest_dependency_chain", max_value=100_000.0)
    slack = require_nonnegative(
        critical_path_slack_days, "critical_path_slack_days", max_value=100_000.0
    )
    shared = require_whole(
        shared_resource_projects, "shared_resource_projects", max_value=1_000_000.0
    )
    dependent_share = with_predecessors / total
    shared_share = shared / total
    return verdict_result(
        (chain >= 5 and slack < 30.0, "long_chain_no_slack_one_slip_moves_all"),
        (shared_share >= 0.5, "shared_resources_promised_many_times"),
        (dependent_share >= 0.8, "programme_tightly_coupled"),
        (chain <= 1, "projects_independent_slippage_local"),
        ok_state="dependency_risk_ordinary",
        dependent_share=round(dependent_share, 4),
        longest_chain=int(chain),
        critical_path_slack_days=slack,
        shared_resource_share=round(shared_share, 4),
    )


def budget_rephasing_plan(
    *,
    total_work_cents: int,
    annual_cap_cents: int,
    inflation_pct: float,
    deferral_penalty_pct: float,
    horizon_years: int,
    protected_share: float,
) -> dict[str, Any]:
    """Rephase a work backlog under an annual spending cap.

    A cap does not make deferred work cheaper. Each year
    spends up to the cap, then the untouched balance is
    repriced by inflation and by the deterioration penalty
    that waiting itself causes: a bearing deferred is not
    the same bearing next year. Protected work is the part
    that cannot move at all, so it is tested against the
    first year's cap before any smoothing is promised.
    The year rows are returned because a completion year
    without the path hides which year breaks.
    """
    total = require_cents(total_work_cents, "total_work_cents", allow_zero=False)
    cap = require_cents(annual_cap_cents, "annual_cap_cents", allow_zero=False)
    inflation = require_percent(inflation_pct, "inflation_pct")
    penalty = require_percent(deferral_penalty_pct, "deferral_penalty_pct")
    horizon = require_count(horizon_years, "horizon_years", max_count=100)
    protected = require_share(protected_share, "protected_share")
    protected_cents = round(total * protected)
    balance = float(total)
    rows: list[dict[str, Any]] = []
    total_spend = 0
    completion_year: int | None = None
    for year in range(1, horizon + 1):
        spend = min(cap, round(balance))
        balance -= spend
        total_spend += spend
        if balance > 0:
            balance *= 1.0 + (inflation + penalty) / 100.0
        rows.append(
            {
                "year": year,
                "spend_cents": spend,
                "cap_utilisation_share": round(spend / cap, 4),
                "balance_after_cents": round(balance),
            }
        )
        if balance <= 0:
            completion_year = year
            break
    return verdict_result(
        (protected_cents > cap, "protected_work_exceeds_first_year_cap"),
        (completion_year is None, "backlog_outlives_the_horizon"),
        (total_spend > total * 1.25, "deferral_cost_exceeds_a_quarter_of_the_work"),
        ok_state="rephasing_completes_within_horizon",
        protected_cents=protected_cents,
        completion_year=completion_year,
        total_spend_cents=total_spend,
        deferral_extra_cents=total_spend - total,
        remaining_cents=round(balance),
        years=rows,
    )


def crew_allocation_waterfill(
    *,
    priority_demand_hours: float,
    standard_demand_hours: float,
    capacity_hours: float,
    overtime_cap_hours: float,
) -> dict[str, Any]:
    """Fill priority work first, then see what is left.

    Crew hours poured evenly across priority and
    standard work starve both. Water-filling serves
    priority demand in full, gives standard work the
    remainder, and only then asks overtime to cover
    the shortfall — so the uncovered hours are named
    before the season starts, not discovered in it.
    """
    priority = require_nonnegative(priority_demand_hours, "priority_demand_hours", max_value=1e7)
    standard = require_nonnegative(standard_demand_hours, "standard_demand_hours", max_value=1e7)
    capacity = require_nonnegative(capacity_hours, "capacity_hours", max_value=1e7)
    overtime_cap = require_nonnegative(overtime_cap_hours, "overtime_cap_hours", max_value=1e7)
    priority_met = min(priority, capacity)
    remaining = capacity - priority_met
    standard_met = min(standard, remaining)
    shortfall = (priority - priority_met) + (standard - standard_met)
    overtime_used = min(shortfall, overtime_cap)
    uncovered = shortfall - overtime_used
    return verdict_result(
        (priority_met < priority, "priority_work_itself_uncovered"),
        (uncovered > 0, "demand_uncovered_after_overtime"),
        (overtime_used > 0, "overtime_needed_to_cover_demand"),
        ok_state="crew_capacity_covers_demand",
        priority_met_hours=round(priority_met, 2),
        standard_met_hours=round(standard_met, 2),
        overtime_used_hours=round(overtime_used, 2),
        uncovered_hours=round(uncovered, 2),
        standard_coverage_share=round(standard_met / standard, 4) if standard else 1.0,
    )


def procurement_lead_time_risk(
    *,
    mean_lead_weeks: float,
    lead_std_weeks: float,
    need_by_weeks: float,
    expedite_premium_share: float,
    order_value_cents: int,
) -> dict[str, Any]:
    """Chance a bearing or joint arrives after it is needed.

    Lead times scatter around their mean; ordering to
    the mean is late half the time. The normal tail
    past the need-by date states the late probability,
    and the expedite premium priced against it states
    whether insurance is cheaper than the gamble.
    """
    mean = require_nonnegative(mean_lead_weeks, "mean_lead_weeks", max_value=520.0)
    std = require_nonnegative(lead_std_weeks, "lead_std_weeks", max_value=520.0)
    need = require_nonnegative(need_by_weeks, "need_by_weeks", max_value=520.0)
    premium = require_share(expedite_premium_share, "expedite_premium_share")
    value = require_cents(order_value_cents, "order_value_cents")
    if std == 0.0:
        late = 1.0 if mean > need else 0.0
    else:
        z = (need - mean) / (std * math.sqrt(2.0))
        late = 0.5 * (1.0 - math.erf(z))
    expedite_cost = round(value * premium)
    return verdict_result(
        (late >= 0.5, "more_likely_late_than_on_time"),
        (late >= 0.2, "late_probability_warrants_expedite_or_buffer"),
        (need < mean, "need_by_inside_mean_lead_time"),
        ok_state="lead_time_buffer_adequate",
        late_probability_share=round(late, 4),
        buffer_weeks=round(need - mean, 2),
        expedite_cost_cents=expedite_cost,
        expected_late_share_of_value_cents=round(late * value),
    )


def critical_path_float(
    *,
    critical_path_weeks: float,
    parallel_path_weeks: float,
    deadline_weeks: float,
    delay_weeks: float,
) -> dict[str, Any]:
    """Float left before delay becomes lateness.

    The critical path sets the finish; the parallel
    path sets how soon a second path becomes critical
    too. Float against the deadline, minus delay already
    spent, states whether the programme is managing
    risk or merely describing it.
    """
    critical = require_nonnegative(critical_path_weeks, "critical_path_weeks", max_value=10_000.0)
    parallel = require_nonnegative(parallel_path_weeks, "parallel_path_weeks", max_value=10_000.0)
    deadline = require_nonnegative(deadline_weeks, "deadline_weeks", max_value=10_000.0)
    delay = require_nonnegative(delay_weeks, "delay_weeks", max_value=10_000.0)
    total_float = deadline - critical
    remaining_float = total_float - delay
    parallel_float = critical - parallel
    return verdict_result(
        (parallel > critical, "parallel_path_is_actually_critical"),
        (remaining_float < 0, "delay_exceeds_float_deadline_missed"),
        (parallel_float <= delay, "second_path_becomes_critical"),
        (remaining_float < 2.0, "float_nearly_spent"),
        ok_state="float_healthy",
        total_float_weeks=round(total_float, 2),
        remaining_float_weeks=round(remaining_float, 2),
        parallel_float_weeks=round(parallel_float, 2),
        forecast_finish_weeks=round(critical + delay, 2),
    )


def resource_levelling_peak(
    *,
    peak_demand: float,
    average_demand: float,
    capacity: float,
    weeks_over_capacity: int,
    total_weeks: int,
) -> dict[str, Any]:
    """Whether demand peaks can be levelled into capacity.

    A programme whose average fits capacity but whose
    peak does not is a hiring-and-firing plan. Peak to
    average ratio and weeks over capacity state whether
    levelling work across the year is possible or the
    peak must be staffed, subcontracted, or slipped.
    """
    peak = require_nonnegative(peak_demand, "peak_demand", max_value=1e9)
    average = require_nonnegative(average_demand, "average_demand", max_value=1e9)
    cap = require_nonnegative(capacity, "capacity", max_value=1e9)
    over = require_count(weeks_over_capacity, "weeks_over_capacity", max_count=10_000, min_count=0)
    total = require_count(total_weeks, "total_weeks", max_count=10_000)
    require_below(over, "weeks_over_capacity", total, "total_weeks", allow_equal=True)
    peak_ratio = peak / average if average else 0.0
    return verdict_result(
        (average > cap, "average_demand_exceeds_capacity_levelling_cannot_save"),
        (peak > cap and over > total / 4, "peak_over_capacity_a_quarter_of_the_year"),
        (peak_ratio >= 1.5, "peak_half_again_the_average"),
        (peak > cap, "peak_above_capacity_level_or_subcontract"),
        ok_state="demand_within_capacity",
        peak_to_average_ratio=round(peak_ratio, 4),
        peak_over_capacity=round(max(peak - cap, 0.0), 2),
        over_capacity_share=round(over / total, 4),
        average_utilisation_share=round(average / cap, 4) if cap else None,
    )


def schedule_risk_percentiles(
    *,
    mean_duration_weeks: float,
    std_weeks: float,
    deadline_weeks: float,
) -> dict[str, Any]:
    """Finish percentiles from duration uncertainty.

    A single finish date hides the spread that decides
    whether a deadline is a plan or a wish. Percentile
    finishes and late probability state the same
    uncertainty in the units decisions use: commit at
    P80, warn at P50, never promise the mean.
    """
    mean = require_nonnegative(mean_duration_weeks, "mean_duration_weeks", max_value=10_000.0)
    std = require_nonnegative(std_weeks, "std_weeks", max_value=10_000.0)
    deadline = require_nonnegative(deadline_weeks, "deadline_weeks", max_value=10_000.0)
    if std == 0.0:
        late = 1.0 if mean > deadline else 0.0
    else:
        z = (deadline - mean) / (std * math.sqrt(2.0))
        late = 0.5 * (1.0 - math.erf(z))
    return verdict_result(
        (late >= 0.5, "deadline_more_likely_missed_than_met"),
        (mean + 0.842 * std > deadline, "p80_finish_past_deadline"),
        (late >= 0.2, "late_probability_material"),
        ok_state="deadline_robust_at_p80",
        p50_finish_weeks=round(mean, 2),
        p80_finish_weeks=round(mean + 0.842 * std, 2),
        p95_finish_weeks=round(mean + 1.645 * std, 2),
        late_probability_share=round(late, 4),
    )


def earned_schedule_forecast(
    *,
    planned_duration_weeks: float,
    percent_complete: float,
    elapsed_weeks: float,
) -> dict[str, Any]:
    """Forecast duration from earned schedule, not spend.

    Percent complete against elapsed time gives earned
    schedule: how much planned time the work done was
    worth. Dividing remaining planned duration by that
    pace forecasts the finish without letting early
    spending flatter a slow programme.
    """
    duration = require_positive(
        planned_duration_weeks, "planned_duration_weeks", max_value=10_000.0
    )
    complete = require_percent(percent_complete, "percent_complete")
    elapsed = require_positive(elapsed_weeks, "elapsed_weeks", max_value=10_000.0)
    earned = duration * complete / 100.0
    pace = earned / elapsed
    forecast = elapsed + (duration - earned) / pace if pace else None
    return verdict_result(
        (complete >= 100.0, "work_complete"),
        (pace == 0, "no_earned_schedule_to_forecast_from"),
        (forecast is not None and forecast >= duration * 1.25, "forecast_quarter_beyond_plan"),
        (pace < 0.9, "earning_schedule_slower_than_time_passes"),
        ok_state="earned_schedule_on_pace",
        earned_schedule_weeks=round(earned, 2),
        schedule_pace=round(pace, 4),
        forecast_duration_weeks=round(forecast, 2) if forecast is not None else None,
        forecast_overrun_weeks=round(forecast - duration, 2) if forecast is not None else None,
    )


def review_queue_delay(
    *,
    arrivals_per_day: float,
    reviews_per_day: float,
) -> dict[str, Any]:
    """Waiting time in a single-server review queue.

    Report review delay explodes as utilisation
    approaches one, long before arrivals exceed
    capacity. Queue wait from arrival and service rates
    states the cliff edge a staffing plan is walking
    toward.
    """
    arrivals = require_positive(arrivals_per_day, "arrivals_per_day", max_value=1e6)
    service = require_positive(reviews_per_day, "reviews_per_day", max_value=1e6)
    utilisation = arrivals / service
    wait_days = None if utilisation >= 1.0 else arrivals / (service * (service - arrivals))
    return verdict_result(
        (utilisation >= 1.0, "queue_grows_without_bound"),
        (utilisation >= 0.9, "queue_wait_exploding_near_capacity"),
        (utilisation >= 0.75, "queue_wait_material"),
        ok_state="queue_wait_short",
        utilisation_share=round(utilisation, 4),
        mean_wait_days=round(wait_days, 4) if wait_days is not None else None,
        mean_queue_length=round(arrivals * wait_days, 2) if wait_days is not None else None,
    )


def learning_curve_hours(
    *,
    first_unit_hours: float,
    units: int,
    learning_rate_share: float,
) -> dict[str, Any]:
    """Unit hours falling with repetition, Wright curve.

    The tenth bearing replacement is not the first:
    crews learn the access, the jacking, the paperwork.
    Unit time at the planned count and the average
    state the saving repetition buys, so estimates stop
    pricing every unit as a first.
    """
    first = require_positive(first_unit_hours, "first_unit_hours", max_value=1e9)
    count = require_count(units, "units", max_count=10_000_000)
    rate = require_positive(learning_rate_share, "learning_rate_share", max_value=1.0)
    exponent = math.log(rate) / math.log(2.0)
    unit_hours = first * count**exponent
    total = first * (count ** (exponent + 1.0)) / (exponent + 1.0) if exponent > -1.0 else first
    return verdict_result(
        (rate >= 0.98, "almost_no_learning_between_units"),
        (count == 1, "single_unit_no_repetition_to_learn_from"),
        (unit_hours <= first * 0.5, "unit_hours_halved_by_repetition"),
        ok_state="learning_saving_moderate",
        unit_hours_at_count=round(unit_hours, 2),
        total_hours_estimate=round(total, 2),
        average_unit_hours=round(total / count, 2),
    )


def critical_chain_buffer(
    *,
    chain_mean_weeks: float,
    task_std_weeks: float,
    tasks: int,
) -> dict[str, Any]:
    """Project buffer sized by root-sum-square variability.

    Padding every task hides buffer where it cannot be
    managed. Pooling task variability at the chain end
    states one visible buffer, smaller than the sum of
    private pads because tasks rarely all run late.
    """
    mean = require_positive(chain_mean_weeks, "chain_mean_weeks", max_value=10_000.0)
    std = require_nonnegative(task_std_weeks, "task_std_weeks", max_value=10_000.0)
    count = require_fleet(tasks, "tasks")
    pooled_std = math.sqrt(count) * std
    buffer_weeks = 1.645 * pooled_std
    naive_pad = count * 1.645 * std
    return verdict_result(
        (buffer_weeks > mean * 0.5, "buffer_over_half_the_chain"),
        (std == 0, "no_variability_no_buffer_needed"),
        (buffer_weeks > mean * 0.25, "buffer_quarter_of_chain"),
        ok_state="buffer_proportionate",
        pooled_std_weeks=round(pooled_std, 2),
        project_buffer_weeks=round(buffer_weeks, 2),
        naive_task_padding_weeks=round(naive_pad, 2),
        committed_weeks=round(mean + buffer_weeks, 2),
    )


def resource_constrained_duration(
    *,
    work_hours: float,
    crew: int,
    productivity_share: float,
    availability_share: float,
    parallel_limit: int,
) -> dict[str, Any]:
    """Duration when crew, not logic, is the constraint.

    Adding people past the parallel limit buys
    congestion, not speed. Effective crew after
    productivity and availability, capped at the
    limit, states the duration the work can actually
    achieve.
    """
    work = require_positive(work_hours, "work_hours", max_value=1e12)
    people = require_fleet(crew, "crew")
    productivity = require_positive(productivity_share, "productivity_share", max_value=1.0)
    availability = require_positive(availability_share, "availability_share", max_value=1.0)
    limit = require_fleet(parallel_limit, "parallel_limit")
    effective_crew = min(people, limit) * productivity * availability
    duration_hours = work / effective_crew
    return verdict_result(
        (people > limit, "crew_beyond_parallel_limit_wasted"),
        (productivity < 0.6, "productivity_assumption_optimistic_to_use"),
        (availability < 0.7, "availability_thin_for_promised_dates"),
        ok_state="resource_plan_workable",
        effective_crew=round(effective_crew, 3),
        duration_hours=round(duration_hours, 2),
        duration_weeks=round(duration_hours / 40.0, 2),
    )


def earned_value_indices(
    *,
    planned_value_cents: int,
    earned_value_cents: int,
    actual_cost_cents: int,
    budget_at_completion_cents: int,
) -> dict[str, Any]:
    """Cost and schedule performance in one pair of indices.

    Spending on plan while earning less is overrun in
    disguise. CPI and SPI together, with forecast at
    completion, state whether the budget survives the
    current pace.
    """
    planned = require_cents(planned_value_cents, "planned_value_cents", allow_zero=False)
    earned = require_cents(earned_value_cents, "earned_value_cents")
    actual = require_cents(actual_cost_cents, "actual_cost_cents", allow_zero=False)
    budget = require_cents(
        budget_at_completion_cents, "budget_at_completion_cents", allow_zero=False
    )
    cpi = earned / actual
    spi = earned / planned
    forecast = budget / cpi if cpi else None
    return verdict_result(
        (cpi < 0.85 and spi < 0.85, "over_cost_and_behind_schedule"),
        (cpi < 0.9, "cost_performance_poor"),
        (spi < 0.9, "schedule_performance_poor"),
        ok_state="earned_value_healthy",
        cost_performance_index=round(cpi, 4),
        schedule_performance_index=round(spi, 4),
        forecast_at_completion_cents=round(forecast) if forecast is not None else None,
        cost_variance_cents=earned - actual,
        schedule_variance_cents=earned - planned,
    )


def contingency_drawdown(
    *,
    contingency_cents: int,
    contingency_spent_cents: int,
    percent_complete: float,
) -> dict[str, Any]:
    """Contingency burn against physical progress.

    Contingency spent faster than work progresses
    leaves the risky half of the job uninsured. Burn
    ratio against percent complete states whether the
    reserve survives to where it is needed.
    """
    contingency = require_cents(contingency_cents, "contingency_cents", allow_zero=False)
    spent = require_cents(contingency_spent_cents, "contingency_spent_cents")
    complete = require_percent(percent_complete, "percent_complete")
    spent_share = spent / contingency
    burn = spent_share / (complete / 100.0) if complete else None
    return verdict_result(
        (spent > contingency, "contingency_exhausted"),
        (burn is not None and burn >= 1.49, "contingency_burning_half_again_too_fast"),
        (burn is not None and burn > 1.1, "contingency_burning_ahead_of_progress"),
        ok_state="contingency_burn_proportionate",
        spent_share=round(spent_share, 4),
        burn_ratio=round(burn, 4) if burn is not None else None,
        remaining_cents=contingency - spent,
    )


def buffer_consumption(
    *,
    buffer_days: float,
    buffer_consumed_days: float,
    work_complete_share: float,
) -> dict[str, Any]:
    """Buffer burn against work actually completed.

    Consuming three quarters of the buffer at half
    the work means the buffer, not the plan, is
    carrying delivery. Burn ratio states whether
    protection will outlast the remaining work.
    """
    buffer = require_positive(buffer_days, "buffer_days", max_value=36_500.0)
    consumed = require_nonnegative(buffer_consumed_days, "buffer_consumed_days", max_value=36_500.0)
    complete = require_share(work_complete_share, "work_complete_share")
    consumed_share = consumed / buffer
    burn = consumed_share / complete if complete else None
    return verdict_result(
        (consumed >= buffer, "buffer_fully_consumed"),
        (burn is not None and burn >= 1.5, "buffer_burning_half_again_work_rate"),
        (complete == 0 and consumed > 0, "buffer_spent_before_work_started"),
        ok_state="buffer_consumption_in_line",
        consumed_share=round(consumed_share, 4),
        burn_ratio=round(burn, 4) if burn is not None else None,
        buffer_remaining_days=round(max(buffer - consumed, 0.0), 2),
    )


def lookahead_reliability(
    *,
    planned_tasks: int,
    completed_tasks: int,
    constraint_free_share: float,
) -> dict[str, Any]:
    """Percent plan complete against constraint readiness.

    Low completion with constraints cleared points at
    estimating; low completion with constraints open
    points at lookahead discipline. The pair states
    which failure the weekly plan is showing.
    """
    planned = require_population(planned_tasks, "planned_tasks")
    completed = require_count(completed_tasks, "completed_tasks", max_count=1_000_000, min_count=0)
    require_below(completed, "completed_tasks", planned, "planned_tasks", allow_equal=True)
    ready = require_share(constraint_free_share, "constraint_free_share")
    ppc = completed / planned
    return verdict_result(
        (ppc < 0.6 and ready >= 0.9, "plan_unreliable_despite_clear_constraints"),
        (ppc < 0.6, "plan_completion_low"),
        (ready < 0.7, "constraints_blocking_lookahead"),
        ok_state="lookahead_reliable",
        percent_plan_complete=round(ppc, 4),
        missed_tasks=planned - completed,
    )


def constraint_ageing(
    *,
    constraints_open: int,
    median_age_days: float,
    lookahead_weeks: int,
) -> dict[str, Any]:
    """Open constraints aged against the lookahead window.

    Constraints older than the window they were
    meant to clear are not being managed, merely
    listed. Age against window states whether
    lookahead discipline is real.
    """
    open_count = require_count(
        constraints_open, "constraints_open", max_count=1_000_000, min_count=0
    )
    age = require_nonnegative(median_age_days, "median_age_days", max_value=36_500.0)
    weeks = require_count(lookahead_weeks, "lookahead_weeks", max_count=520)
    window_days = weeks * 7
    return verdict_result(
        (age > window_days * 2, "constraints_twice_lookahead_age"),
        (age > window_days, "constraints_older_than_lookahead"),
        ok_state="constraints_within_lookahead",
        window_days=window_days,
        age_to_window_ratio=round(age / window_days, 4),
        constraints_open=open_count,
    )


def mobilisation_lead(
    *,
    notice_days: int,
    mobilisation_days: int,
    window_days: int,
) -> dict[str, Any]:
    """Notice plus mobilisation against the work window.

    Possession windows are wasted when crews are
    still mobilising as they open. Lead against
    window states how much notice the plan
    actually needs to give.
    """
    notice = require_count(notice_days, "notice_days", max_count=36_500, min_count=0)
    mobilisation = require_days(mobilisation_days, "mobilisation_days")
    window = require_days(window_days, "window_days")
    lead = notice + mobilisation
    return verdict_result(
        (mobilisation > window, "mobilisation_longer_than_window"),
        (lead > window * 2, "lead_twice_the_window"),
        ok_state="mobilisation_fits_window",
        total_lead_days=lead,
        mobilisation_share_of_window=round(mobilisation / window, 4),
    )


def work_front_readiness(
    *,
    fronts_total: int,
    fronts_ready: int,
    crews_available: int,
) -> dict[str, Any]:
    """Ready work fronts against crews to man them.

    Crews idle without ready fronts; fronts
    ready without crews decay. The balance
    states which side of the match to fix.
    """
    total = require_population(fronts_total, "fronts_total")
    ready = require_count(fronts_ready, "fronts_ready", max_count=1_000_000, min_count=0)
    require_below(ready, "fronts_ready", total, "fronts_total", allow_equal=True)
    crews = require_count(crews_available, "crews_available", max_count=1_000_000, min_count=0)
    return verdict_result(
        (ready < crews, "crews_waiting_for_fronts"),
        (ready > crews * 2, "fronts_ready_without_crews"),
        ok_state="fronts_and_crews_balanced",
        ready_share=round(ready / total, 4),
        idle_crews=max(crews - ready, 0),
    )


def permit_lead_time(
    *,
    permits_needed: int,
    approval_weeks_each: float,
    parallel_share: float,
    weeks_available: float,
) -> dict[str, Any]:
    """Permit approvals against the mobilisation window.

    Sequential permits eat the window before
    work starts. Parallel share states how
    much of the queue can run at once.
    """
    permits = require_fleet(permits_needed, "permits_needed")
    each = require_positive(approval_weeks_each, "approval_weeks_each", max_value=520.0)
    parallel = require_share(parallel_share, "parallel_share")
    available = require_positive(weeks_available, "weeks_available", max_value=5200.0)
    sequential = permits * each * (1.0 - parallel) + each * parallel
    return verdict_result(
        (sequential > available, "permits_exceed_window"),
        (sequential > available * 0.75, "permits_consume_most_of_window"),
        ok_state="permits_fit_window",
        approval_weeks=round(sequential, 2),
        slack_weeks=round(available - sequential, 2),
    )


def float_erosion(
    *,
    original_float_days: float,
    remaining_float_days: float,
    work_complete_share: float,
) -> dict[str, Any]:
    """Float consumed against work completed.

    Float eroding faster than progress means
    the critical path is arriving early.
    Erosion pace states the warning level.
    """
    original = require_positive(original_float_days, "original_float_days", max_value=36_500.0)
    remaining = require_nonnegative(
        remaining_float_days, "remaining_float_days", max_value=36_500.0
    )
    complete = require_share(work_complete_share, "work_complete_share")
    consumed_share = 1.0 - remaining / original
    return verdict_result(
        (remaining == 0.0, "float_exhausted"),
        (consumed_share > complete * 1.5 and complete > 0, "float_eroding_ahead_of_progress"),
        ok_state="float_erosion_in_line",
        consumed_share=round(consumed_share, 4),
        remaining_days=remaining,
    )


def milestone_slippage(
    *,
    milestones_total: int,
    milestones_late: int,
    average_slip_days: float,
) -> dict[str, Any]:
    """Late milestone share and average slip.

    Occasional late milestones are weather;
    most milestones late is climate. Share
    and slip size state which regime applies.
    """
    total = require_population(milestones_total, "milestones_total")
    late = require_count(milestones_late, "milestones_late", max_count=1_000_000, min_count=0)
    require_below(late, "milestones_late", total, "milestones_total", allow_equal=True)
    slip = require_nonnegative(average_slip_days, "average_slip_days", max_value=36_500.0)
    share = late / total
    return verdict_result(
        (share >= 0.5, "most_milestones_late"),
        (slip >= 30.0 and late > 0, "average_slip_over_a_month"),
        ok_state="milestones_tracking",
        late_share=round(share, 4),
        total_slip_days=round(late * slip, 2),
    )


def possession_utilisation(
    *,
    possession_hours: float,
    productive_hours: float,
    setup_hours: float,
) -> dict[str, Any]:
    """Productive share of a track possession.

    Possessions consumed by setup and waiting
    waste the scarcest resource on the railway.
    Productive share states the waste.
    """
    possession = require_positive(possession_hours, "possession_hours", max_value=100_000.0)
    productive = require_nonnegative(productive_hours, "productive_hours", max_value=100_000.0)
    require_below(productive, "productive_hours", possession, "possession_hours", allow_equal=True)
    setup = require_nonnegative(setup_hours, "setup_hours", max_value=100_000.0)
    share = productive / possession
    return verdict_result(
        (share < 0.5, "half_possession_unproductive"),
        (setup > productive, "setup_exceeds_productive_work"),
        ok_state="possession_well_used",
        productive_share=round(share, 4),
        unproductive_hours=round(possession - productive, 2),
    )


def access_conflict_rate(
    *,
    access_requests: int,
    conflicts: int,
    resolved_share: float,
) -> dict[str, Any]:
    """Access conflicts against requests and resolution.

    Conflicting access demands signal over-
    subscription of the network. Conflict rate
    and resolution state the pressure.
    """
    requests = require_population(access_requests, "access_requests")
    conflict_count = require_count(conflicts, "conflicts", max_count=1_000_000, min_count=0)
    require_below(conflict_count, "conflicts", requests, "access_requests", allow_equal=True)
    resolved = require_share(resolved_share, "resolved_share")
    rate = conflict_count / requests
    return verdict_result(
        (rate >= 0.25, "quarter_of_access_requests_conflict"),
        (resolved < 0.8 and conflict_count > 0, "conflicts_left_unresolved"),
        ok_state="access_conflicts_managed",
        conflict_rate=round(rate, 4),
        unresolved_conflicts=round(conflict_count * (1.0 - resolved)),
    )


def resource_histogram_peak(
    *,
    peak_demand: float,
    average_demand: float,
    capacity: float,
) -> dict[str, Any]:
    """Peak-to-average resource demand against capacity.

    Spiky histograms force hiring for the peak.
    Peak ratio and capacity headroom state
    whether levelling can save the plan.
    """
    peak = require_nonnegative(peak_demand, "peak_demand", max_value=1e9)
    average = require_positive(average_demand, "average_demand", max_value=1e9)
    cap = require_positive(capacity, "capacity", max_value=1e9)
    ratio = peak / average
    return verdict_result(
        (peak > cap, "peak_exceeds_capacity"),
        (ratio >= 2.0, "peak_double_average"),
        ok_state="histogram_workable",
        peak_to_average=round(ratio, 4),
        capacity_headroom=round(cap - peak, 4),
    )


def schedule_compression_cost(
    *,
    days_saved: float,
    compression_cost_cents: int,
    daily_delay_cost_cents: int,
) -> dict[str, Any]:
    """Crashing cost against delay cost saved.

    Compressing a schedule buys days at a price.
    Cost per day against delay cost states
    whether crashing pays.
    """
    days = require_positive(days_saved, "days_saved", max_value=36_500.0)
    cost = require_cents(compression_cost_cents, "compression_cost_cents")
    daily = require_cents(daily_delay_cost_cents, "daily_delay_cost_cents", allow_zero=False)
    per_day = cost / days
    return verdict_result(
        (per_day > daily, "crashing_costs_more_than_delay"),
        (per_day < daily * 0.5, "crashing_cheap_against_delay"),
        ok_state="crashing_marginal",
        cost_per_day_cents=round(per_day),
        net_saving_cents=round(days * daily - cost),
    )


def weather_window_reliability(
    *,
    workable_days: int,
    total_days: int,
    required_days: int,
) -> dict[str, Any]:
    """Workable weather days against required days.

    Marine and lifting work lives on weather
    windows. Workable share against requirement
    states whether the season suffices.
    """
    workable = require_days(workable_days, "workable_days")
    total = require_days(total_days, "total_days")
    required = require_days(required_days, "required_days")
    require_below(workable, "workable_days", total, "total_days", allow_equal=True)
    return verdict_result(
        (workable < required, "weather_window_short_of_requirement"),
        (workable < required * 1.25, "weather_window_tight"),
        ok_state="weather_window_ample",
        workable_share=round(workable / total, 4),
        spare_days=workable - required,
    )


def possession_productivity(
    *,
    productive_hours: float,
    possession_hours: float,
    setup_hours: float,
) -> dict[str, Any]:
    """Productive share of a track possession.

    Setup and handback eat short possessions.
    Productive share states whether longer
    possessions would pay.
    """
    productive = require_nonnegative(productive_hours, "productive_hours", max_value=1e9)
    possession = require_positive(possession_hours, "possession_hours", max_value=1e9)
    setup = require_nonnegative(setup_hours, "setup_hours", max_value=1e9)
    require_below(productive, "productive_hours", possession, "possession_hours", allow_equal=True)
    return verdict_result(
        (productive / possession < 0.5, "half_possession_unproductive"),
        (setup / possession >= 0.25, "setup_eats_possession"),
        ok_state="possession_productive",
        productive_share=round(productive / possession, 4),
    )


def access_scaffold_cost(
    *,
    scaffold_area_m2: float,
    hire_cents_per_m2_week: int,
    weeks_erected: int,
) -> dict[str, Any]:
    """Scaffold hire cost over erected weeks.

    Access left standing burns hire. Area,
    rate and weeks state the standing cost.
    """
    area = require_positive(scaffold_area_m2, "scaffold_area_m2", max_value=1e9)
    rate = require_cents(hire_cents_per_m2_week, "hire_cents_per_m2_week")
    weeks = require_weeks(weeks_erected, "weeks_erected")
    total = area * rate * weeks
    return verdict_result(
        (weeks >= 52, "scaffold_standing_a_year"),
        (weeks >= 26, "scaffold_standing_half_year"),
        ok_state="scaffold_duration_ordinary",
        total_hire_cents=round(total),
        weekly_hire_cents=round(area * rate),
    )


def crane_lift_window(
    *,
    lifts_required: int,
    lifts_per_day: float,
    window_days: int,
) -> dict[str, Any]:
    """Crane lifts against the available window.

    Lifts that cannot fit the window need a
    bigger crane or a longer possession.
    Capacity states the fit.
    """
    lifts = require_population(lifts_required, "lifts_required")
    per_day = require_positive(lifts_per_day, "lifts_per_day", max_value=10_000.0)
    window = require_days(window_days, "window_days")
    capacity = per_day * window
    return verdict_result(
        (lifts > capacity, "lifts_exceed_window_capacity"),
        (lifts > capacity * 0.8, "lift_window_tight"),
        ok_state="lift_window_ample",
        capacity_lifts=round(capacity, 4),
        days_required=round(lifts / per_day, 4),
    )
