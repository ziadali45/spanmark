"""Budget allocation: choose the work programme a budget can fund.

Candidate work orders each carry an estimated cost and a priority
value derived from defect severity and bridge risk. Selecting the
best affordable set is a knapsack problem; with programme-scale
candidate counts and costs rounded to whole thousands of currency
units, an exact dynamic program over the budget is fast and gives
the provably best programme rather than a greedy approximation.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_finite_range,
    state_result,
)

# Priority weights: emergency work dominates any number of low items
# of comparable cost, but cost still breaks ties inside a class.
PRIORITY_WEIGHT = {"emergency": 1000, "high": 400, "normal": 150, "low": 50}
UNIT_CENTS = 100_000  # dynamic program granularity: 1,000 currency units
# The exact program is quadratic in candidates times budget units;
# beyond this many cells the caller is told to narrow the scope
# instead of the process allocating an unbounded table.
MAX_PROGRAM_CELLS = 20_000_000


def _candidates(store: Store, bridge_id: int | None) -> list[dict[str, Any]]:
    rows = store.fetch_all(
        """
        SELECT w.id, w.code, w.bridge_id, w.priority, w.estimated_cents,
               d.severity AS defect_severity
        FROM work_orders w
        LEFT JOIN defects d ON d.id = w.defect_id
        WHERE w.status = 'draft'
          AND (? IS NULL OR w.bridge_id = ?)
        ORDER BY w.id
        """,
        (bridge_id, bridge_id),
    )
    for row in rows:
        severity = int(row["defect_severity"]) if row["defect_severity"] else 0
        row.update(_candidate_fields(str(row["priority"]), severity, int(row["estimated_cents"])))
    return rows


def _candidate_fields(priority: str, severity: int, estimated_cents: int) -> dict[str, Any]:
    """Priority value and rounded-up budget units for one candidate."""
    value = PRIORITY_WEIGHT[priority] + severity * 25
    return state_result(
        "candidate_severe" if severity >= 4 else "candidate_ranked",
        value=value,
        units=max(1, -(-estimated_cents // UNIT_CENTS)),
    )


def _knapsack(candidates: list[dict[str, Any]], capacity: int) -> tuple[list[int], int]:
    """Exact best-value subset by dynamic program over budget units.

    Returns the chosen candidate indexes and their total
    value. The table is the proof: every subset is priced,
    so the answer is the optimum rather than a greedy order
    that happened to fit.
    """
    best: list[list[int]] = [[0] * (capacity + 1) for _ in range(len(candidates) + 1)]
    for i, item in enumerate(candidates, start=1):
        units = int(item["units"])
        value = int(item["value"])
        previous, current = best[i - 1], best[i]
        for cap in range(capacity + 1):
            take = previous[cap - units] + value if units <= cap else 0
            current[cap] = max(previous[cap], take)
    chosen: list[int] = []
    cap = capacity
    for i in range(len(candidates), 0, -1):
        if best[i][cap] != best[i - 1][cap]:
            chosen.append(i - 1)
            cap -= int(candidates[i - 1]["units"])
    chosen.reverse()
    return chosen, best[len(candidates)][capacity]


def allocate_budget(
    store: Store, *, budget_cents: int, bridge_id: int | None = None
) -> dict[str, Any]:
    """Exact best-value subset of draft work within the budget.

    Costs are rounded up to whole units for the program, so the
    selected set never exceeds the real budget; the rounding loss
    is reported as unallocated headroom.
    """
    budget = require_cents(budget_cents, "budget_cents")
    if bridge_id is not None:
        store.require_row("bridges", bridge_id)
    candidates = _candidates(store, bridge_id)
    # Capacity beyond the total candidate cost buys nothing, so
    # the table is sized by the work available, not by however
    # large a budget number the caller typed.
    total_units = sum(int(item["units"]) for item in candidates)
    capacity = min(budget // UNIT_CENTS, total_units)
    if (len(candidates) + 1) * (capacity + 1) > MAX_PROGRAM_CELLS:
        raise ValidationError(
            "allocation scope too large for exact program; narrow by bridge or budget"
        )
    chosen_indexes, total_value = _knapsack(candidates, capacity)
    chosen = [candidates[index] for index in chosen_indexes]
    spent = sum(int(item["estimated_cents"]) for item in chosen)
    return state_result(
        "programme_selected" if chosen else "nothing_affordable_selected",
        budget_cents=budget,
        candidates=len(candidates),
        selected=len(chosen),
        total_value=total_value,
        spent_cents=spent,
        unallocated_cents=budget - spent,
        items=[_selected_item(item) for item in chosen],
    )


def _selected_item(item: dict[str, Any]) -> dict[str, Any]:
    """The public shape of one selected candidate."""
    return state_result(
        "selected_for_programme",
        work_order_id=item["id"],
        code=item["code"],
        bridge_id=item["bridge_id"],
        priority=item["priority"],
        estimated_cents=item["estimated_cents"],
        value=item["value"],
    )


def allocation_efficiency(
    *,
    budget_cents: int,
    spent_cents: int,
    selected_value: int,
    candidate_value: int,
    candidate_cost_cents: int,
) -> dict[str, Any]:
    """How much of the available value a budget actually bought.

    Spending the whole budget is not the achievement;
    capturing the priority value is. Comparing value share
    with spend share separates a budget that bought the
    right work from one that merely bought work, and the
    unallocated remainder names the rounding headroom the
    exact program could not use.
    """
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    spent = require_cents(spent_cents, "spent_cents")
    selected = require_cents(selected_value, "selected_value")
    available = require_cents(candidate_value, "candidate_value")
    candidate_cost = require_cents(candidate_cost_cents, "candidate_cost_cents")
    spend_share = spent / budget if budget else 0.0
    value_share = selected / available if available else 0.0
    state = first_failure_state(
        (available == 0, "no_candidate_value"),
        (value_share >= 0.9, "budget_captures_most_value"),
        (spend_share >= 0.95 and value_share < 0.5, "budget_spent_on_low_value"),
        (value_share < 0.5, "most_value_unfunded"),
        ok_state="allocation_balanced",
    )
    return state_result(
        state,
        spend_share=round(spend_share, 4),
        value_capture_share=round(value_share, 4),
        unallocated_cents=budget - spent,
        unfunded_value=available - selected,
        candidate_cost_cents=candidate_cost,
    )


def marginal_budget_value(
    *,
    current_value: int,
    value_with_increment: int,
    increment_cents: int,
    previous_increment_value_per_million: float,
) -> dict[str, Any]:
    """What the next slice of budget buys, against the last.

    The first money into a programme buys emergency work;
    later money buys progressively less urgent work, and
    somewhere the curve flattens into cosmetics. Pricing
    the next increment's value per million beside the
    previous increment's states where on that curve the
    programme sits, which is the honest form of a budget
    bid: not that more is better, but what this much more
    specifically purchases.
    """
    current = require_cents(current_value, "current_value")
    enlarged = require_cents(value_with_increment, "value_with_increment")
    increment = require_cents(increment_cents, "increment_cents", allow_zero=False)
    previous_rate = require_finite_range(
        previous_increment_value_per_million,
        "previous_increment_value_per_million",
        0.0,
        1_000_000.0,
    )
    gained = enlarged - current
    rate = gained / (increment / 100_000_000.0)
    if gained <= 0:
        verdict = "increment_buys_no_value"
    elif previous_rate and rate < 0.25 * previous_rate:
        verdict = "marginal_value_collapsed"
    elif previous_rate and rate < 0.6 * previous_rate:
        verdict = "marginal_value_fading"
    else:
        verdict = "increment_still_buys_real_work"
    return state_result(
        verdict,
        value_gained=gained,
        value_per_million_cents=round(rate, 2),
        previous_value_per_million=previous_rate,
        rate_ratio=round(rate / previous_rate, 4) if previous_rate else None,
    )


def allocation_regret(
    *,
    optimal_value: int,
    greedy_value: int,
    optimal_spent_cents: int,
    greedy_spent_cents: int,
    candidates: int,
) -> dict[str, Any]:
    """What a greedy programme would have left on the table.

    The exact program exists because greedy selection —
    take the best value per cent until the money runs
    out — feels optimal and usually is not, stranding
    budget in gaps no remaining candidate fits while a
    different combination would have filled them. Regret
    prices that feeling: the value difference between
    the provable optimum and the greedy set, beside the
    spend difference, because a greedy set that spends
    less and captures nearly the value is a defensible
    simplification, while one that spends the same for
    materially less value is money converted into the
    appearance of decisiveness. Where regret is small
    across many programmes, the exact machinery can be
    retired honestly; where it is not, this is the
    evidence that keeps it.
    """
    optimal = require_cents(optimal_value, "optimal_value")
    greedy = require_cents(greedy_value, "greedy_value")
    optimal_spent = require_cents(optimal_spent_cents, "optimal_spent_cents")
    greedy_spent = require_cents(greedy_spent_cents, "greedy_spent_cents")
    count = require_finite_range(float(candidates), "candidates", 0.0, 1_000_000.0)
    regret = optimal - greedy
    regret_share = regret / optimal if optimal else 0.0
    if regret <= 0:
        verdict = "greedy_matches_optimum_here"
    elif regret_share >= 0.15:
        verdict = "greedy_leaves_material_value"
    elif greedy_spent < optimal_spent and regret_share < 0.05:
        verdict = "greedy_defensible_simplification"
    else:
        verdict = "exact_programme_earns_its_keep"
    return state_result(
        verdict,
        regret_value=regret,
        regret_share=round(regret_share, 4),
        spend_difference_cents=optimal_spent - greedy_spent,
        candidates=int(count),
    )


def candidate_pool_health(
    *,
    candidates: int,
    candidates_costed: int,
    candidates_with_defect_link: int,
    stale_estimate_share: float,
    budget_cents: int,
    pool_cost_cents: int,
) -> dict[str, Any]:
    """Whether the candidate pool deserves an exact programme.

    Optimising over a pool of uncosted, unlinked, or
    stale-estimated work orders produces an exact
    answer to the wrong question, and its precision
    lends the pool a credibility it has not earned.
    Costing coverage comes first, because an uncosted
    candidate is invisible to the budget; defect linkage
    next, because value without a defect behind it is
    assertion; estimate age after that. Only a pool
    that passes those checks, and exceeds the budget
    enough for choice to matter, earns the exact
    programme over a ranked list.
    """
    total = require_finite_range(float(candidates), "candidates", 1.0, 1_000_000.0)
    costed = require_finite_range(float(candidates_costed), "candidates_costed", 0.0, 1_000_000.0)
    linked = require_finite_range(
        float(candidates_with_defect_link), "candidates_with_defect_link", 0.0, 1_000_000.0
    )
    stale = require_finite_range(stale_estimate_share, "stale_estimate_share", 0.0, 1.0)
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    pool = require_cents(pool_cost_cents, "pool_cost_cents")
    costed_share = costed / total
    linked_share = linked / total
    if costed_share < 0.9:
        verdict = "pool_uncosted_optimisation_premature"
    elif linked_share < 0.7:
        verdict = "pool_value_unlinked_to_defects"
    elif stale >= 0.4:
        verdict = "pool_estimates_stale_reprice_first"
    elif pool <= budget:
        verdict = "pool_fits_budget_no_choice_needed"
    else:
        verdict = "pool_ready_for_exact_programme"
    return state_result(
        verdict,
        costed_share=round(costed_share, 4),
        defect_linked_share=round(linked_share, 4),
        pool_to_budget_ratio=round(pool / budget, 4),
    )


def allocation_fairness(
    *,
    regions_total: int,
    regions_funded: int,
    largest_region_share: float,
    need_share_of_largest_region: float,
    smallest_region_funded_share: float,
) -> dict[str, Any]:
    """Whether allocation follows need or political weight.

    Funded share against need share for the largest
    region states the tilt; unfunded regions state
    who the programme never reaches; the smallest
    region's funded share states whether fairness
    is a floor or a slogan.
    """
    regions = require_finite_range(float(regions_total), "regions_total", 1.0, 100_000.0)
    funded = require_finite_range(float(regions_funded), "regions_funded", 0.0, 100_000.0)
    largest = require_finite_range(largest_region_share, "largest_region_share", 0.0, 1.0)
    need = require_finite_range(
        need_share_of_largest_region, "need_share_of_largest_region", 0.0, 1.0
    )
    smallest = require_finite_range(
        smallest_region_funded_share, "smallest_region_funded_share", 0.0, 1.0
    )
    funded_share = funded / regions
    tilt = largest - need
    if tilt >= 0.2:
        verdict = "largest_region_funded_beyond_need"
    elif funded_share < 0.5:
        verdict = "half_the_regions_unreached"
    elif smallest == 0.0:
        verdict = "smallest_region_never_funded"
    elif abs(tilt) <= 0.05:
        verdict = "allocation_follows_need"
    else:
        verdict = "allocation_tilted_but_broad"
    return state_result(
        verdict,
        regions_funded_share=round(funded_share, 4),
        largest_region_tilt_share=round(tilt, 4),
        smallest_region_funded_share=smallest,
    )
