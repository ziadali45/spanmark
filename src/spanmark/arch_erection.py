"""Arch erection: temporary stays and closure.

Arches are erected on falsework or by cantilever
with temporary stays. Stay forces and closure
temperature state stability.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def temporary_stay_force(
    *,
    arch_segment_weight_t: float,
    stay_angle_degrees: float,
    cantilever_length_m: float,
    anchor_distance_m: float,
) -> dict[str, Any]:
    """Temporary stay force holding arch cantilever.

    Segment weight moment about springing balanced
    by stay vertical component states stay size.
    """
    require_positive_fields(
        arch_segment_weight_t=arch_segment_weight_t,
        stay_angle_degrees=stay_angle_degrees,
        cantilever_length_m=cantilever_length_m,
        anchor_distance_m=anchor_distance_m,
    )
    moment = arch_segment_weight_t * cantilever_length_m
    lever = anchor_distance_m * math.sin(math.radians(stay_angle_degrees))
    stay_force_t = moment / lever
    return {
        "state": "temporary_stay_sized",
        "stay_force_t": round(stay_force_t, 4),
        "stay_force_kn": round(stay_force_t * 9.81, 4),
    }


def arch_closure_gap(
    *,
    span_m: float,
    temperature_change_c: float,
    thermal_coefficient_per_c: float = 12e-6,
) -> dict[str, Any]:
    """Crown gap change with temperature before closure.

    Thermal expansion moves arch tips; gap at
    closure temperature states jacking needed.
    """
    require_positive_fields(span_m=span_m, thermal_coefficient_per_c=thermal_coefficient_per_c)
    gap_change_mm = span_m * thermal_coefficient_per_c * temperature_change_c * 1000.0
    if abs(gap_change_mm) > 50.0:
        state = "closure_gap_large_jack_tips"
    elif abs(gap_change_mm) > 20.0:
        state = "closure_gap_material_time_pour"
    else:
        state = "closure_gap_small"
    return {
        "state": state,
        "gap_change_mm": round(gap_change_mm, 4),
    }
