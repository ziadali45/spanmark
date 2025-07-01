"""Sediment transport past piers and through openings.

A river carries its bed with it; where the opening slows
the flow the load drops and buries what should stay clear,
and where it speeds up the bed is stripped. Screening
compares bed shear against the grain's critical shear.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_positive,
    state_result,
)

WATER_DENSITY_KG_M3 = 1_000.0
SEDIMENT_DENSITY_KG_M3 = 2_650.0
SHIELDS_CRITICAL = 0.047


def sediment_assessment(
    *,
    flow_depth_m: float,
    slope: float,
    grain_diameter_mm: float,
    opening_width_m: float,
    channel_width_m: float,
) -> dict[str, Any]:
    """Judge bed mobility from Shields stress at the opening."""
    depth = require_positive(flow_depth_m, "flow_depth_m", max_value=100.0)
    gradient = require_positive(slope, "slope", max_value=0.5)
    grain = require_positive(grain_diameter_mm, "grain_diameter_mm", max_value=1_000.0)
    opening = require_positive(opening_width_m, "opening_width_m", max_value=10_000.0)
    channel = require_positive(channel_width_m, "channel_width_m", max_value=10_000.0)
    shear_pa = WATER_DENSITY_KG_M3 * 9.81 * depth * gradient
    critical_pa = (
        SHIELDS_CRITICAL * (SEDIMENT_DENSITY_KG_M3 - WATER_DENSITY_KG_M3) * 9.81 * grain / 1_000.0
    )
    mobility = round(shear_pa / critical_pa, 4)
    contraction = round(opening / channel, 4)
    state = first_failure_state(
        (mobility > 3.0 and contraction < 0.7, "bed_stripping"),
        (mobility > 1.0, "bed_mobile"),
        (mobility < 0.5 and contraction < 0.7, "deposition_risk"),
    )
    return state_result(
        state,
        bed_shear_pa=round(shear_pa, 3),
        critical_shear_pa=round(critical_pa, 3),
        mobility_ratio=mobility,
        contraction_ratio=contraction,
    )
