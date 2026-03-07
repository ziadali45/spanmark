"""Forward outlook: known commitments against future budgets."""

from __future__ import annotations

from typing import Any

from spanmark import inspection_cost, renewal
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_finite_range,
    require_int_range,
    require_share,
    verdict_result,
)


def _row_int(row: dict[str, Any] | None, key: str) -> int:
    """An aggregate column as int, zero when the query found no row."""
    return int(row[key]) if row else 0


def budget_outlook(store: Store, *, fiscal_year: int) -> dict[str, Any]:
    budgets = store.fetch_all(
        """
        SELECT category, allocated_cents FROM budgets
        WHERE fiscal_year = ? ORDER BY category
        """,
        (fiscal_year,),
    )
    committed = store.fetch_one(
        """
        SELECT COALESCE(SUM(w.estimated_cents), 0) AS committed_cents,
               COALESCE(SUM(w.actual_cents), 0) AS spent_cents,
               COUNT(*) AS orders
        FROM work_orders w JOIN budgets b ON b.id = w.budget_id
        WHERE b.fiscal_year = ?
          AND w.status IN ('approved', 'scheduled', 'in_progress', 'completed')
        """,
        (fiscal_year,),
    )
    backlog = store.fetch_one(
        """
        SELECT COALESCE(SUM(estimated_cost_cents), 0) AS backlog_cents,
               COUNT(*) AS open_defects
        FROM defects WHERE status IN ('open', 'monitor', 'repair_planned')
        """
    )
    allocated = sum(int(row["allocated_cents"]) for row in budgets)
    committed_cents = _row_int(committed, "committed_cents")
    backlog_cents = _row_int(backlog, "backlog_cents")
    remaining = allocated - committed_cents
    covered = remaining >= backlog_cents
    return verdict_result(
        (covered, "backlog_covered_by_remaining_budget"),
        ok_state="backlog_exceeds_remaining_budget",
        fiscal_year=fiscal_year,
        allocated_cents=allocated,
        committed_cents=committed_cents,
        spent_cents=_row_int(committed, "spent_cents"),
        remaining_cents=remaining,
        backlog_cents=backlog_cents,
        open_defects=_row_int(backlog, "open_defects"),
        backlog_covered=covered,
        budgets=budgets,
    )


def investment_outlook(store: Store, *, fiscal_year: int) -> dict[str, Any]:
    outlook = budget_outlook(store, fiscal_year=fiscal_year)
    inspections = inspection_cost.programme_cost(store, kind="routine")
    renewals = renewal.renewal_programme(store, horizon_years=10)
    outlook.pop("state")
    return verdict_result(
        ok_state="investment_outlook_stated",
        **outlook,
        routine_inspection_cents=inspections["total_estimated_cents"],
        renewal_candidates=renewals["candidates"],
        renewal_estimated_cents=renewals["total_estimated_cents"],
    )


def _backlog_inputs(
    backlog_cents: int, committed_share: float, backlog_growth_pct: float, *, committed_max: float
) -> tuple[float, float, float]:
    """Backlog, committed share, and growth rate, bounded once.

    The projection and its inverse must argue about the same
    backlog, so both validate through here; only the inverse
    caps the committed share below one, where grossing up
    would divide by nothing.
    """
    backlog = float(require_cents(backlog_cents, "backlog_cents"))
    committed = require_finite_range(committed_share, "committed_share", 0.0, committed_max)
    growth = require_finite_range(backlog_growth_pct, "backlog_growth_pct", -50.0, 100.0) / 100.0
    return backlog, committed, growth


def _walk_backlog(
    backlog: float, growth: float, horizon: int, available_for_year: Any
) -> tuple[int | None, float, float, float]:
    """Year-by-year backlog walk shared by flat and ramped funding."""
    cleared_in = 0 if backlog == 0.0 else None
    cumulative_available = 0.0
    peak_backlog = backlog
    for year in range(1, horizon + 1):
        if cleared_in is not None:
            break
        available = available_for_year(year)
        cumulative_available += available
        backlog = backlog * (1.0 + growth) - available
        peak_backlog = max(peak_backlog, backlog)
        if backlog <= 0.0:
            cleared_in = year
    return cleared_in, cumulative_available, peak_backlog, backlog


def funding_gap_projection(
    *,
    backlog_cents: int,
    annual_budget_cents: int,
    committed_share: float,
    backlog_growth_pct: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Years for the uncommitted budget to clear the backlog.

    Only the uncommitted share of each year's budget can
    attack the backlog, and the backlog itself grows as new
    defects arrive and old ones worsen. Walking year by
    year states the clearance year, or that the gap widens
    forever at the stated funding level — the two answers a
    funding bid actually needs.
    """
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=1.0
    )
    budget = float(require_cents(annual_budget_cents, "annual_budget_cents"))
    horizon = require_int_range(horizon_years, "horizon_years", 1, 50)
    available = budget * (1.0 - committed)
    years = []
    cleared_in = 0 if backlog == 0.0 else None
    for year in range(1, horizon + 1):
        if cleared_in is not None:
            break
        backlog = backlog * (1.0 + growth) - available
        years.append(
            verdict_result(
                (backlog <= 0.0, "backlog_cleared_this_year"),
                ok_state="backlog_remaining",
                year=year,
                backlog_cents=round(max(backlog, 0.0)),
            )
        )
        if backlog <= 0.0:
            cleared_in = year
    return verdict_result(
        (cleared_in is not None, "backlog_clears_within_horizon"),
        ok_state="funding_gap_persists",
        annual_available_cents=round(available),
        cleared_in_years=cleared_in,
        backlog_after_horizon_cents=years[-1]["backlog_cents"] if years else 0,
        gap_widening=cleared_in is None and available <= backlog * growth,
        years=years,
    )


def required_budget(
    *,
    backlog_cents: int,
    backlog_growth_pct: float,
    committed_share: float,
    target_years: int,
    current_budget_cents: int,
) -> dict[str, Any]:
    """Annual budget that clears the backlog in exactly the target years.

    The projection walks forward from a stated budget; a
    funding bid needs the inverse. Each year's available
    share retires backlog that would otherwise have grown
    for the remaining years, so the required available sum
    is the grown backlog divided by the growth-weighted
    count of payment years, grossed up for the committed
    share that never reaches the backlog at all.
    """
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=0.99
    )
    target = require_int_range(target_years, "target_years", 1, 50)
    current = float(require_cents(current_budget_cents, "current_budget_cents"))
    grown = backlog * (1.0 + growth) ** target
    payment_weight = sum((1.0 + growth) ** year for year in range(target))
    available = grown / payment_weight if payment_weight else 0.0
    required = available / (1.0 - committed)
    uplift = (required - current) / current if current else 0.0
    return verdict_result(
        (backlog == 0.0, "no_backlog_to_clear"),
        (required <= current, "current_budget_clears_in_target"),
        (uplift <= 0.25, "modest_uplift_clears_in_target"),
        ok_state="major_uplift_needed_for_target",
        required_available_cents=round(available),
        required_budget_cents=round(required),
        current_budget_cents=round(current),
        uplift_share=round(uplift, 4),
        target_years=target,
    )


def funding_ramp(
    *,
    backlog_cents: int,
    starting_budget_cents: int,
    budget_ramp_pct: float,
    committed_share: float,
    backlog_growth_pct: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Clearance year when the budget itself ramps each year.

    A flat budget that never clears a growing backlog is
    not the only funding shape on offer: settlements often
    promise a percentage uplift a year. Compounding the
    budget while the backlog compounds against it names
    whether the ramp ever catches up, and the cumulative
    available sum spent by the clearance year, which is
    the figure a multi-year settlement actually commits.
    """
    backlog, committed, growth = _backlog_inputs(
        backlog_cents, committed_share, backlog_growth_pct, committed_max=1.0
    )
    budget = float(require_cents(starting_budget_cents, "starting_budget_cents"))
    ramp = require_finite_range(budget_ramp_pct, "budget_ramp_pct", -50.0, 100.0) / 100.0
    horizon = require_int_range(horizon_years, "horizon_years", 1, 50)

    def available_for(year: int) -> float:
        return budget * (1.0 + ramp) ** (year - 1) * (1.0 - committed)

    cleared_in, cumulative_available, peak_backlog, backlog = _walk_backlog(
        backlog, growth, horizon, available_for
    )
    return verdict_result(
        (cleared_in == 0, "no_backlog_to_clear"),
        (cleared_in is not None, "ramp_clears_backlog"),
        (ramp > growth, "ramp_catching_up_beyond_horizon"),
        ok_state="ramp_never_catches_backlog",
        cleared_in_years=cleared_in,
        cumulative_available_cents=round(cumulative_available),
        peak_backlog_cents=round(max(peak_backlog, 0.0)),
        backlog_after_horizon_cents=round(max(backlog, 0.0)),
    )


def commitment_profile(
    *,
    annual_budget_cents: int,
    committed_next_year_cents: int,
    committed_year_after_cents: int,
    committed_later_cents: int,
    backlog_cents: int,
) -> dict[str, Any]:
    """How much of future budgets is already spoken for.

    A budget looks generous until the commitments carried
    into it are counted: multi-year contracts, deferred
    renewals, and work approved but not yet done all arrive
    before the year does. Profiling the committed share of
    the next two years and everything beyond states how
    much genuine choice the owner still has, and comparing
    the uncommitted remainder against the backlog says
    whether that choice is large enough to matter. Where
    later commitments already exceed a full year's budget,
    the programme is borrowing from successors who have not
    agreed to lend, and the profile names that plainly
    instead of letting each year discover it separately.
    """
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    next_year = require_cents(committed_next_year_cents, "committed_next_year_cents")
    year_after = require_cents(committed_year_after_cents, "committed_year_after_cents")
    later = require_cents(committed_later_cents, "committed_later_cents")
    backlog = require_cents(backlog_cents, "backlog_cents")
    total_committed = next_year + year_after + later
    free_next_year = budget - next_year
    backlog_coverage = free_next_year / backlog if backlog else None
    return verdict_result(
        (next_year > budget, "next_year_overcommitted"),
        (later > budget, "later_years_borrowed_against"),
        (bool(backlog) and free_next_year < backlog, "free_budget_cannot_cover_backlog"),
        ok_state="commitments_leave_real_choice",
        total_committed_cents=total_committed,
        committed_years_of_budget=round(total_committed / budget, 3),
        next_year_committed_share=round(next_year / budget, 4),
        year_after_committed_share=round(year_after / budget, 4),
        free_next_year_cents=free_next_year,
        backlog_coverage_share=round(backlog_coverage, 4) if backlog_coverage else None,
    )


def funding_stability(
    *,
    annual_budget_cents: int,
    budget_variation_share: float,
    years_of_flat_budget: int,
    inflation_pct_per_year: float,
    backlog_growth_share_per_year: float,
) -> dict[str, Any]:
    """Whether funding is stable in the terms that matter.

    A flat cash budget under inflation is a falling
    real budget, and a falling real budget against a
    growing backlog is a network being managed into
    decline by arithmetic nobody voted for. Variation
    states the planning problem separately: a budget
    that swings by a third year to year cannot let
    multi-year contracts honestly, whatever its average.
    Real-terms change per year combines the two so the
    verdict names the direction, not just the noise.
    """
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    variation = require_finite_range(budget_variation_share, "budget_variation_share", 0.0, 10.0)
    flat = require_finite_range(float(years_of_flat_budget), "years_of_flat_budget", 0.0, 100.0)
    inflation = require_finite_range(inflation_pct_per_year, "inflation_pct_per_year", -10.0, 100.0)
    backlog_growth = require_finite_range(
        backlog_growth_share_per_year, "backlog_growth_share_per_year", -1.0, 10.0
    )
    real_change = -inflation / 100.0 if flat > 0 else 0.0
    return verdict_result(
        (variation >= 0.33, "budget_swings_prevent_multi_year_contracts"),
        (
            flat >= 3 and inflation >= 3.0 and backlog_growth > 0,
            "flat_cash_falling_real_growing_backlog",
        ),
        (real_change <= -0.05, "real_budget_falling_fast"),
        (backlog_growth >= 0.1, "backlog_outgrowing_funding"),
        ok_state="funding_stable_in_real_terms",
        annual_budget_cents=budget,
        real_change_share_per_year=round(real_change, 4),
        budget_variation_share=variation,
        backlog_growth_share_per_year=backlog_growth,
    )


def outlook_scenario_spread(
    *,
    optimistic_backlog_cents: int,
    central_backlog_cents: int,
    pessimistic_backlog_cents: int,
    annual_budget_cents: int,
    scenarios_with_probabilities: int,
) -> dict[str, Any]:
    """Whether scenario planning states a spread or a wish.

    Three scenarios whose backlogs differ by two
    percent are one scenario wearing three hats.
    The spread against budget states how many years
    of funding separate the futures; probabilities
    stated or not states whether anyone will own
    which future they planned for. A pessimistic
    case below the central case is a labelling
    error that planning will faithfully execute.
    """
    optimistic = require_cents(optimistic_backlog_cents, "optimistic_backlog_cents")
    central = require_cents(central_backlog_cents, "central_backlog_cents")
    pessimistic = require_cents(pessimistic_backlog_cents, "pessimistic_backlog_cents")
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    probabilities = require_finite_range(
        float(scenarios_with_probabilities), "scenarios_with_probabilities", 0.0, 100.0
    )
    spread_years = (pessimistic - optimistic) / budget
    return verdict_result(
        (not optimistic <= central <= pessimistic, "scenarios_mislabelled_not_ordered"),
        (spread_years < 0.5, "scenarios_one_future_three_hats"),
        (probabilities == 0, "scenarios_without_probabilities_unowned"),
        (spread_years >= 5.0, "futures_five_budget_years_apart"),
        ok_state="scenario_spread_honest",
        spread_budget_years=round(spread_years, 2),
        central_backlog_years=round(central / budget, 2),
        scenarios_with_probabilities=int(probabilities),
    )


def funding_cliff(
    *,
    funding_before_cents: int,
    funding_after_cents: int,
    commitments_cents: int,
) -> dict[str, Any]:
    """Funding drop against standing commitments.

    A cliff year strands commitments priced
    for the old budget. Drop share and cover
    state the shortfall.
    """
    before = require_cents(funding_before_cents, "funding_before_cents", allow_zero=False)
    after = require_cents(funding_after_cents, "funding_after_cents")
    commitments = require_cents(commitments_cents, "commitments_cents")
    drop = (before - after) / before
    return verdict_result(
        (after < commitments, "funding_below_commitments"),
        (drop >= 0.3, "funding_cliff_steep"),
        ok_state="funding_transition_manageable",
        drop_share=round(drop, 4),
        shortfall_cents=max(commitments - after, 0),
    )


def backlog_burn_rate(
    *,
    backlog_cents: int,
    annual_spend_cents: int,
    annual_growth_share: float,
) -> dict[str, Any]:
    """Backlog clearance against deterioration growth.

    Spending below the growth rate never
    clears the backlog. Net burn states
    whether the queue shrinks.
    """
    backlog = require_cents(backlog_cents, "backlog_cents", allow_zero=False)
    spend = require_cents(annual_spend_cents, "annual_spend_cents")
    growth = require_share(annual_growth_share, "annual_growth_share")
    growth_cents = backlog * growth
    net = spend - growth_cents
    return verdict_result(
        (net <= 0, "backlog_growing_despite_spend"),
        (backlog / net > 20.0 if net > 0 else False, "backlog_clearance_over_twenty_years"),
        ok_state="backlog_clearing",
        net_burn_cents=round(net),
        clearance_years=round(backlog / net, 4) if net > 0 else None,
    )


def funding_volatility(
    *,
    mean_annual_cents: int,
    standard_deviation_cents: int,
    years_observed: int,
) -> dict[str, Any]:
    """Funding variability against its mean.

    Volatile funding breaks multi-year plans.
    Coefficient of variation states planning
    risk.
    """
    mean = require_cents(mean_annual_cents, "mean_annual_cents", allow_zero=False)
    deviation = require_cents(standard_deviation_cents, "standard_deviation_cents")
    years = require_int_range(years_observed, "years_observed", 1, 500)
    variation = deviation / mean
    return verdict_result(
        (years < 5, "too_few_years_to_judge_volatility"),
        (variation >= 0.3, "funding_highly_volatile"),
        ok_state="funding_stable",
        coefficient_of_variation=round(variation, 4),
    )


def commitment_coverage(
    *,
    committed_cents: int,
    budget_cents: int,
    contingency_share: float,
) -> dict[str, Any]:
    """Commitments against budget plus contingency.

    Commitments beyond budget plus contingency
    are unfunded promises. Coverage states it.
    """
    committed = require_cents(committed_cents, "committed_cents")
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    contingency = require_share(contingency_share, "contingency_share")
    available = budget * (1.0 + contingency)
    return verdict_result(
        (committed > available, "commitments_exceed_budget_and_contingency"),
        (committed > budget, "commitments_eat_contingency"),
        ok_state="commitments_covered",
        coverage_share=round(committed / budget, 4),
        headroom_cents=round(available - committed),
    )


def scenario_funding_range(
    *,
    pessimistic_cents: int,
    central_cents: int,
    optimistic_cents: int,
    need_cents: int,
) -> dict[str, Any]:
    """Funding scenarios against assessed need.

    Even optimistic funding below need means
    the plan is unfunded in every future.
    Range states the gap honestly.
    """
    pessimistic = require_cents(pessimistic_cents, "pessimistic_cents")
    central = require_cents(central_cents, "central_cents")
    optimistic = require_cents(optimistic_cents, "optimistic_cents")
    need = require_cents(need_cents, "need_cents", allow_zero=False)
    spread = optimistic - pessimistic
    return verdict_result(
        (optimistic < need, "unfunded_in_all_scenarios"),
        (central < need, "central_scenario_underfunded"),
        ok_state="funding_scenarios_cover_need",
        spread_cents=spread,
        central_gap_cents=need - central,
        optimistic_cover_share=round(optimistic / need, 4),
    )


def inflation_erosion(
    *,
    budget_cents: int,
    inflation_share_per_year: float,
    years: int,
    uplift_share_per_year: float,
) -> dict[str, Any]:
    """Real-terms budget erosion over years.

    Flat cash budgets shrink in real terms.
    Real value states purchasing power left.
    """
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    inflation = require_share(inflation_share_per_year, "inflation_share_per_year")
    span = require_int_range(years, "years", 1, 100)
    uplift = require_share(uplift_share_per_year, "uplift_share_per_year")
    nominal = budget * (1.0 + uplift) ** span
    real = nominal / (1.0 + inflation) ** span
    return verdict_result(
        (real < budget * 0.8, "real_budget_eroded_fifth"),
        (real < budget, "real_budget_shrinking"),
        ok_state="real_budget_held",
        nominal_cents=round(nominal),
        real_cents=round(real),
        real_change_share=round(real / budget - 1.0, 4),
    )
