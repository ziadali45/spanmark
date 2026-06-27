"""Intervention selection: best condition gain per budget.

Maintenance budgets never cover every candidate.
Knapsack selection states the set of interventions
maximising condition gain inside the budget, and
what was left unfunded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


@dataclass(frozen=True)
class Intervention:
    """A candidate intervention with cost and gain."""

    code: str
    cost_units: int
    condition_gain: float

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("intervention code must not be blank")
        require_positive_fields(
            cost_units=float(self.cost_units),
            condition_gain=self.condition_gain,
        )


def select_within_budget(
    *,
    candidates: list[Intervention],
    budget_units: int,
) -> dict[str, Any]:
    """Exact knapsack selection maximising condition gain.

    Dynamic programming over budget units keeps the
    best gain for every spend; backtracking names
    the funded set rather than a greedy guess.
    """
    require_nonnegative_fields(budget_units=float(budget_units))
    best = [0.0] * (budget_units + 1)
    chosen: list[list[str]] = [[] for _ in range(budget_units + 1)]
    for candidate in candidates:
        for spend in range(budget_units, candidate.cost_units - 1, -1):
            trial_gain = best[spend - candidate.cost_units] + candidate.condition_gain
            if trial_gain > best[spend]:
                best[spend] = trial_gain
                chosen[spend] = chosen[spend - candidate.cost_units] + [candidate.code]
    funded = chosen[budget_units]
    spent = sum(candidate.cost_units for candidate in candidates if candidate.code in funded)
    return {
        "state": "selection_optimised",
        "funded_codes": funded,
        "total_gain": round(best[budget_units], 4),
        "budget_spent_units": spent,
        "budget_remaining_units": budget_units - spent,
        "unfunded_count": len(candidates) - len(funded),
    }
