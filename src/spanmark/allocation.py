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
        row["value"] = PRIORITY_WEIGHT[str(row["priority"])] + severity * 25
        row["units"] = max(1, -(-int(row["estimated_cents"]) // UNIT_CENTS))
    return rows


def allocate_budget(
    store: Store, *, budget_cents: int, bridge_id: int | None = None
) -> dict[str, Any]:
    """Exact best-value subset of draft work within the budget.

    Costs are rounded up to whole units for the program, so the
    selected set never exceeds the real budget; the rounding loss
    is reported as unallocated headroom.
    """
    if budget_cents < 0:
        raise ValidationError("budget_cents must not be negative")
    if bridge_id is not None:
        store.require_row("bridges", bridge_id)
    candidates = _candidates(store, bridge_id)
    # Capacity beyond the total candidate cost buys nothing, so
    # the table is sized by the work available, not by however
    # large a budget number the caller typed.
    total_units = sum(int(item["units"]) for item in candidates)
    capacity = min(budget_cents // UNIT_CENTS, total_units)
    if (len(candidates) + 1) * (capacity + 1) > MAX_PROGRAM_CELLS:
        raise ValidationError(
            "allocation scope too large for exact program; narrow by bridge or budget"
        )
    # best[i][c] = best value using first i candidates within c units.
    best: list[list[int]] = [[0] * (capacity + 1) for _ in range(len(candidates) + 1)]
    for i, item in enumerate(candidates, start=1):
        units = int(item["units"])
        value = int(item["value"])
        previous, current = best[i - 1], best[i]
        for cap in range(capacity + 1):
            current[cap] = previous[cap]
            if units <= cap and previous[cap - units] + value > current[cap]:
                current[cap] = previous[cap - units] + value
    chosen: list[dict[str, Any]] = []
    cap = capacity
    for i in range(len(candidates), 0, -1):
        if best[i][cap] != best[i - 1][cap]:
            item = candidates[i - 1]
            chosen.append(item)
            cap -= int(item["units"])
    chosen.reverse()
    spent = sum(int(item["estimated_cents"]) for item in chosen)
    return {
        "budget_cents": budget_cents,
        "candidates": len(candidates),
        "selected": len(chosen),
        "total_value": best[len(candidates)][capacity],
        "spent_cents": spent,
        "unallocated_cents": budget_cents - spent,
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
