"""Pile foundations: carrying bridges on deep ground.

Where surface soil cannot bear, piles reach down
to strength through shaft friction and end bearing.
Pile capacity, group effects, and settlement decide
how many piles a pier needs and how they share load.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def pile_capacity(
    *,
    pile_diameter_m: float,
    pile_length_m: float,
    shaft_friction_kpa: float,
    end_bearing_kpa: float,
) -> dict[str, Any]:
    """Axial capacity from shaft friction and end bearing.

    Shaft friction grows with surface area, end
    bearing with toe area; long slender piles live
    by friction, short fat piles by their toes.
    """
    for name, value in (
        ("pile_diameter_m", pile_diameter_m),
        ("pile_length_m", pile_length_m),
        ("shaft_friction_kpa", shaft_friction_kpa),
        ("end_bearing_kpa", end_bearing_kpa),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    shaft_area = math.pi * pile_diameter_m * pile_length_m
    toe_area = math.pi / 4.0 * pile_diameter_m**2
    shaft_capacity = shaft_area * shaft_friction_kpa
    toe_capacity = toe_area * end_bearing_kpa
    total = shaft_capacity + toe_capacity
    friction_share = shaft_capacity / total
    if friction_share >= 0.8:
        state = "friction_pile_dominant"
    elif friction_share <= 0.3:
        state = "end_bearing_pile_dominant"
    else:
        state = "combined_resistance_pile"
    return {
        "state": state,
        "shaft_capacity_kn": round(shaft_capacity, 4),
        "toe_capacity_kn": round(toe_capacity, 4),
        "total_capacity_kn": round(total, 4),
        "friction_share": round(friction_share, 4),
        "allowable_capacity_kn": round(total / 2.5, 4),
    }


def pile_group(
    *,
    pier_load_kn: float,
    single_pile_allowable_kn: float,
    pile_spacing_m: float,
    pile_diameter_m: float,
) -> dict[str, Any]:
    """Pile count and group efficiency for a pier.

    Closely spaced piles interfere: group capacity is
    less than the sum of singles. Spacing states the
    efficiency penalty the design must pay.
    """
    if pier_load_kn <= 0.0:
        raise ValidationError("pier load must be positive")
    if single_pile_allowable_kn <= 0.0:
        raise ValidationError("single pile capacity must be positive")
    if pile_spacing_m <= 0.0 or pile_diameter_m <= 0.0:
        raise ValidationError("spacing and diameter must be positive")
    spacing_ratio = pile_spacing_m / pile_diameter_m
    if spacing_ratio >= 6.0:
        efficiency = 1.0
    elif spacing_ratio >= 3.0:
        efficiency = 0.85
    else:
        efficiency = 0.7
    effective_capacity = single_pile_allowable_kn * efficiency
    piles_needed = math.ceil(pier_load_kn / effective_capacity)
    if spacing_ratio < 3.0:
        state = "piles_too_close_group_penalty_high"
    elif piles_needed > 50:
        state = "pile_group_very_large"
    else:
        state = "pile_group_sized"
    return {
        "state": state,
        "spacing_ratio": round(spacing_ratio, 4),
        "group_efficiency": efficiency,
        "effective_pile_capacity_kn": round(effective_capacity, 4),
        "piles_needed": piles_needed,
        "group_capacity_kn": round(piles_needed * effective_capacity, 4),
    }
