"""Negative skin friction on piles through settling fill.

Where approach fill consolidates around a pile, the soil
hangs on the shaft instead of holding it up: drag load
adds to the structural load, the neutral plane sinks, and
the pile settles with the fill it was meant to bypass.
Screening drag load, neutral plane depth, and remaining
capacity names whether sleeving or bitumen coating is
money well spent.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Drag load beyond this share of working load consumes the
# margin the pile test was supposed to prove.
DRAG_SHARE_LIMIT = 0.35


def drag_load_kn(
    *, diameter_m: float, settling_depth_m: float, unit_weight_kn_m3: float, beta: float
) -> float:
    """Shaft drag from effective stress over the settling layer.

    Unit drag grows with depth as overburden builds, so
    the total is the triangular stress diagram integrated
    around the shaft perimeter.
    """
    diameter = require_positive(diameter_m, "diameter_m", max_value=5.0)
    depth = require_positive(settling_depth_m, "settling_depth_m", max_value=100.0)
    weight = require_positive(unit_weight_kn_m3, "unit_weight_kn_m3", max_value=30.0)
    coefficient = require_finite_range(beta, "beta", 0.0, 1.0)
    perimeter = math.pi * diameter
    return round(perimeter * coefficient * weight * depth**2 / 2.0, 3)


def neutral_plane_m(
    *, settling_depth_m: float, pile_length_m: float, toe_stiffness_ratio: float
) -> float:
    """Depth where soil and pile settlement agree.

    A stiff toe holds the pile while soil slides past for
    most of the settling layer; a soft toe lets the pile
    follow the soil down and the neutral plane rises.
    """
    settling = require_positive(settling_depth_m, "settling_depth_m", max_value=100.0)
    length = require_positive(pile_length_m, "pile_length_m", max_value=200.0)
    stiffness = require_finite_range(toe_stiffness_ratio, "toe_stiffness_ratio", 0.0, 1.0)
    return round(min(settling * (0.5 + 0.5 * stiffness), length), 3)


def downdrag_assessment(
    *,
    diameter_m: float,
    settling_depth_m: float,
    unit_weight_kn_m3: float,
    beta: float,
    pile_length_m: float,
    toe_stiffness_ratio: float,
    working_load_kn: float,
    pile_capacity_kn: float,
) -> dict[str, Any]:
    """Screen drag load against capacity and working margin."""
    working = require_positive(working_load_kn, "working_load_kn", max_value=100_000.0)
    capacity = require_positive(pile_capacity_kn, "pile_capacity_kn", max_value=200_000.0)
    drag = drag_load_kn(
        diameter_m=diameter_m,
        settling_depth_m=settling_depth_m,
        unit_weight_kn_m3=unit_weight_kn_m3,
        beta=beta,
    )
    total = working + drag
    state = first_failure_state(
        (total > capacity, "pile_overloaded_with_drag"),
        (drag / working > DRAG_SHARE_LIMIT, "drag_share_high"),
        (settling_depth_m >= pile_length_m, "no_bearing_layer_reached"),
        ok_state="acceptable",
    )
    return {
        "drag_load_kn": drag,
        "total_load_kn": round(total, 3),
        "drag_share": round(drag / working, 4),
        "neutral_plane_m": neutral_plane_m(
            settling_depth_m=settling_depth_m,
            pile_length_m=pile_length_m,
            toe_stiffness_ratio=toe_stiffness_ratio,
        ),
        "state": state,
    }


def slip_layer_assessment(
    *,
    drag_load_kn: float,
    residual_share: float,
    coating_thickness_mm: float,
    soil_temperature_c: float,
    design_life_years: float,
    coating_life_years: float,
) -> dict[str, Any]:
    """Screen bitumen slip layers against downdrag.

    The coating shears instead of gripping settling
    soil, but only while it stays soft and intact;
    cold ground stiffens it and ageing cracks it back
    to full drag.
    """
    drag = require_positive(drag_load_kn, "drag_load_kn", max_value=1_000_000.0)
    residual = require_finite_range(residual_share, "residual_share", 0.0, 1.0)
    thickness = require_positive(coating_thickness_mm, "coating_thickness_mm", max_value=100.0)
    temperature = require_finite_range(soil_temperature_c, "soil_temperature_c", -20.0, 60.0)
    design = require_positive(design_life_years, "design_life_years", max_value=200.0)
    coating = require_positive(coating_life_years, "coating_life_years", max_value=200.0)
    effective = drag * residual
    state = first_failure_state(
        (coating < design, "coating_life_short"),
        (temperature < 5.0, "coating_stiffened_cold"),
        (thickness < 1.0, "coating_too_thin"),
        (residual > 0.3, "residual_drag_high"),
        ok_state="acceptable",
    )
    return {"effective_drag_kn": round(effective, 4), "state": state}
