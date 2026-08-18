"""Condition index: one number from element states.

Element condition quantities roll into a bridge
health index weighted by element importance.
Weighting states whether the index reflects
structure or paintwork.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


@dataclass(frozen=True)
class ElementCondition:
    """Condition quantities for one element type."""

    code: str
    quantity: float
    good_share: float
    fair_share: float
    poor_share: float
    severe_share: float
    importance_weight: float = 1.0

    def __post_init__(self) -> None:
        shares = self.good_share + self.fair_share + self.poor_share + self.severe_share
        require_positive_fields(
            quantity=self.quantity,
            importance_weight=self.importance_weight,
        )
        if abs(shares - 1.0) > 1e-6:
            raise ValidationError("condition shares must sum to one")


def health_index(*, elements: list[ElementCondition]) -> dict[str, Any]:
    """Weighted bridge health index from element conditions.

    State values descend from good to severe; quantity
    and importance weight each element. The index and
    severe share together state overall health.
    """
    if not elements:
        raise ValidationError("at least one element is required")
    state_values = (1.0, 0.75, 0.4, 0.0)
    weighted_total = 0.0
    weight_sum = 0.0
    severe_quantity = 0.0
    total_quantity = 0.0
    for element in elements:
        shares = (
            element.good_share,
            element.fair_share,
            element.poor_share,
            element.severe_share,
        )
        paired = zip(shares, state_values, strict=True)
        element_score = sum(share * value for share, value in paired)
        weight = element.quantity * element.importance_weight
        weighted_total += element_score * weight
        weight_sum += weight
        severe_quantity += element.severe_share * element.quantity
        total_quantity += element.quantity
    index = weighted_total / weight_sum * 100.0
    severe_share = severe_quantity / total_quantity
    if index >= 85.0:
        state = "bridge_health_good"
    elif index >= 70.0:
        state = "bridge_health_fair"
    elif index >= 50.0:
        state = "bridge_health_poor"
    else:
        state = "bridge_health_critical"
    return {
        "state": state,
        "health_index": round(index, 4),
        "severe_share": round(severe_share, 4),
        "elements_counted": len(elements),
    }
