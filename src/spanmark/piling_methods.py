"""Piling methods: bored, driven, and CFA selection.

Pile method drives noise, spoil, and programme.
Ground, diameter, and neighbour sensitivity state
method choice.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def method_selection(
    *,
    diameter_mm: float,
    depth_m: float,
    noise_sensitive: bool,
    contaminated_ground: bool = False,
) -> dict[str, Any]:
    """Piling method recommendation by constraints.

    Driven piles are fast but noisy; bored piles
    suit large diameters and sensitive neighbours
    at spoil cost.
    """
    require_positive_fields(diameter_mm=diameter_mm, depth_m=depth_m)
    if diameter_mm > 1200.0:
        method = "rotary_bored"
    elif noise_sensitive:
        method = "continuous_flight_auger"
    elif contaminated_ground:
        method = "driven_displacement_no_spoil"
    else:
        method = "driven_precast"
    return {
        "state": "method_selected",
        "recommended_method": method,
    }


def pile_group_efficiency(
    *,
    pile_count: int,
    spacing_diameters: float,
) -> dict[str, Any]:
    """Pile group efficiency by spacing.

    Closely spaced piles interact and lose capacity;
    efficiency states group capacity against single
    piles summed.
    """
    require_positive_fields(pile_count=float(pile_count), spacing_diameters=spacing_diameters)
    if spacing_diameters >= 3.0:
        efficiency = 1.0
    elif spacing_diameters >= 2.5:
        efficiency = 0.9
    elif spacing_diameters >= 2.0:
        efficiency = 0.8
    else:
        efficiency = 0.65
    if pile_count < 1:
        raise ValidationError("at least one pile is required")
    return {
        "state": "group_efficiency_derived",
        "efficiency": efficiency,
        "effective_piles": round(pile_count * efficiency, 4),
    }
