"""Scour protection: armouring foundations against the river.

Riprap, mattresses, and collars keep flowing water
from excavating around piers. Protection sizing
states stone size against flow velocity, apron
extent against scour depth, and whether the
existing armour still covers the hole it was
placed to prevent.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def riprap_stone_size(
    *,
    flow_velocity_ms: float,
    flow_depth_m: float,
    stone_density_kg_m3: float = 2650.0,
) -> dict[str, Any]:
    """Median stone size stable in the design flow.

    Stone stability scales with velocity squared and
    submerged weight; undersized riprap is gravel the
    river rearranges, oversized riprap is money sunk
    in the channel.
    """
    if flow_velocity_ms <= 0.0:
        raise ValidationError("flow velocity must be positive")
    if flow_depth_m <= 0.0:
        raise ValidationError("flow depth must be positive")
    if stone_density_kg_m3 <= 1000.0:
        raise ValidationError("stone must be denser than water")
    specific_gravity = stone_density_kg_m3 / 1000.0
    d50 = 0.692 * flow_velocity_ms**2 / (2.0 * 9.81 * (specific_gravity - 1.0))
    layer_thickness = max(2.0 * d50, 0.3)
    if d50 > 1.0:
        state = "riprap_stone_very_large_consider_mattress"
    elif d50 > 0.5:
        state = "riprap_stone_large"
    else:
        state = "riprap_stone_standard"
    return {
        "state": state,
        "d50_m": round(d50, 4),
        "d100_m": round(d50 * 1.8, 4),
        "layer_thickness_m": round(layer_thickness, 4),
        "stone_mass_kg": round(4.0 / 3.0 * math.pi * (d50 / 2.0) ** 3 * stone_density_kg_m3, 4),
    }
