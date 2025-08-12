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
from spanmark.validation import first_failure_state, require_cents, state_result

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


def _candidate_fields(priority: str, severity: int, estimated_cents: int) -> dict[str, int]:
    """Priority value and rounded-up budget units for one candidate."""
    return {
        "value": PRIORITY_WEIGHT[priority] + severity * 25,
        "units": max(1, -(-estimated_cents // UNIT_CENTS)),
    }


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
            current[cap] = previous[cap]
            if units <= cap and previous[cap - units] + value > current[cap]:
                current[cap] = previous[cap - units] + value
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
    return {
        "budget_cents": budget,
        "candidates": len(candidates),
        "selected": len(chosen),
        "total_value": total_value,
        "spent_cents": spent,
        "unallocated_cents": budget - spent,
        "items": [
            {
                "work_order_id": item["id"],
                "code": item["code"],
                "bridge_id": item["bridge_id"],
                "priority": item["priority"],
                "estimated_cents": item["estimated_cents"],
                "value": item["value"],
            }
            for item in chosen
        ],
    }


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
