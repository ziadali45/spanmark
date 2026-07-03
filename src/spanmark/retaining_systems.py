"""Retaining systems: sheet piles, secant walls, anchors.

Deep excavations beside water and roads need
retention. Wall type, embedment, and anchor load
state stability.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def cantilever_embedment(
    *,
    retained_height_m: float,
    soil_friction_angle_degrees: float = 30.0,
    safety_factor: float = 1.5,
) -> dict[str, Any]:
    """Embedment depth for cantilever sheet pile wall.

    Passive resistance below formation balances
    active pressure above; embedment states pile
    length.
    """
    require_positive_fields(
        retained_height_m=retained_height_m,
        soil_friction_angle_degrees=soil_friction_angle_degrees,
        safety_factor=safety_factor,
    )
    friction_rad = math.radians(soil_friction_angle_degrees)
    active_coefficient = (1.0 - math.sin(friction_rad)) / (1.0 + math.sin(friction_rad))
    passive_coefficient = 1.0 / active_coefficient
    ratio = math.sqrt(active_coefficient * safety_factor / passive_coefficient)
    embedment = retained_height_m * ratio / (1.0 - ratio)
    total_length = retained_height_m + embedment
    if embedment > retained_height_m:
        state = "cantilever_embedment_deep_consider_anchors"
    else:
        state = "cantilever_wall_viable"
    return {
        "state": state,
        "embedment_m": round(embedment, 4),
        "pile_length_m": round(total_length, 4),
    }


def anchor_load(
    *,
    retained_height_m: float,
    anchor_spacing_m: float,
    soil_unit_weight_kn_per_m3: float = 18.0,
    active_coefficient: float = 0.33,
) -> dict[str, Any]:
    """Ground anchor load per anchor in a propped wall.

    Active thrust shared by anchors at spacing
    states tendon size and proof load.
    """
    require_positive_fields(
        retained_height_m=retained_height_m,
        anchor_spacing_m=anchor_spacing_m,
        soil_unit_weight_kn_per_m3=soil_unit_weight_kn_per_m3,
        active_coefficient=active_coefficient,
    )
    thrust_per_metre = 0.5 * active_coefficient * soil_unit_weight_kn_per_m3 * retained_height_m**2
    load_per_anchor = thrust_per_metre * anchor_spacing_m * 0.7
    return {
        "state": "anchor_load_derived",
        "thrust_kn_per_metre": round(thrust_per_metre, 4),
        "load_per_anchor_kn": round(load_per_anchor, 4),
        "proof_load_kn": round(load_per_anchor * 1.5, 4),
    }
