"""Carbon accounting: embodied emissions of interventions.

Concrete, steel, and asphalt carry embodied carbon
per unit. Intervention footprints state whether a
repair strategy is carbon-lean or carbon-heavy
against replacement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields

_EMISSION_FACTORS = {
    "concrete_m3": 380.0,
    "steel_t": 1850.0,
    "asphalt_t": 60.0,
    "aggregate_t": 8.0,
    "timber_m3": 120.0,
}


@dataclass(frozen=True)
class MaterialQuantity:
    """A bill quantity of one material."""

    material: str
    quantity: float

    def __post_init__(self) -> None:
        if self.material not in _EMISSION_FACTORS:
            raise ValidationError(f"unknown material {self.material}")
        require_nonnegative_fields(quantity=self.quantity)


def embodied_carbon(*, quantities: list[MaterialQuantity]) -> dict[str, Any]:
    """Total embodied carbon from a bill of quantities.

    Each material multiplies quantity by its emission
    factor; the dominant contributor is named so
    reduction effort targets the right material.
    """
    if not quantities:
        raise ValidationError("at least one quantity is required")
    contributions = {
        item.material: item.quantity * _EMISSION_FACTORS[item.material] for item in quantities
    }
    total_kg = sum(contributions.values())
    dominant = max(contributions, key=lambda material: contributions[material])
    dominant_share = contributions[dominant] / total_kg if total_kg else 0.0
    return {
        "state": "carbon_accounted",
        "total_tonnes_co2e": round(total_kg / 1000.0, 4),
        "dominant_material": dominant,
        "dominant_share": round(dominant_share, 4),
        "contributions_kg": {name: round(value, 4) for name, value in contributions.items()},
    }
