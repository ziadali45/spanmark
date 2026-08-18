"""Masonry arches: the oldest bridges still carrying traffic.

Brick and stone arches carry load in compression
along the thrust line. Ring thickness, span, and
fill depth state capacity.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def arch_thrust_line(
    *,
    span_m: float,
    rise_m: float,
    uniform_load_kn_per_m: float,
    ring_thickness_m: float,
) -> dict[str, Any]:
    """Horizontal thrust and eccentricity in a masonry arch.

    Thrust from span, rise, and load; eccentricity
    against ring thickness states whether the thrust
    line stays in the middle third.
    """
    require_positive_fields(
        span_m=span_m,
        rise_m=rise_m,
        uniform_load_kn_per_m=uniform_load_kn_per_m,
        ring_thickness_m=ring_thickness_m,
    )
    thrust_kn = uniform_load_kn_per_m * span_m**2 / (8.0 * rise_m)
    eccentricity_m = span_m / 100.0
    middle_third = ring_thickness_m / 6.0
    if eccentricity_m > ring_thickness_m / 2.0:
        state = "thrust_line_outside_ring_hinge_formed"
    elif eccentricity_m > middle_third:
        state = "thrust_line_outside_middle_third_cracking"
    else:
        state = "thrust_line_within_middle_third"
    return {
        "state": state,
        "horizontal_thrust_kn": round(thrust_kn, 4),
        "eccentricity_m": round(eccentricity_m, 4),
        "middle_third_limit_m": round(middle_third, 4),
    }


def spandrel_wall_pressure(
    *,
    fill_depth_m: float,
    fill_density_kn_per_m3: float = 18.0,
    earth_pressure_coefficient: float = 0.33,
) -> dict[str, Any]:
    """Lateral pressure from fill on spandrel walls.

    Fill over the arch pushes spandrel walls outward;
    pressure at springing states bulging risk.
    """
    require_nonnegative_fields(fill_depth_m=fill_depth_m)
    require_positive_fields(
        fill_density_kn_per_m3=fill_density_kn_per_m3,
        earth_pressure_coefficient=earth_pressure_coefficient,
    )
    pressure_kpa = earth_pressure_coefficient * fill_density_kn_per_m3 * fill_depth_m
    resultant_kn_per_m = 0.5 * pressure_kpa * fill_depth_m
    if pressure_kpa > 30.0:
        state = "spandrel_pressure_high_check_bulging"
    elif pressure_kpa > 15.0:
        state = "spandrel_pressure_moderate"
    else:
        state = "spandrel_pressure_low"
    return {
        "state": state,
        "max_pressure_kpa": round(pressure_kpa, 4),
        "resultant_kn_per_m": round(resultant_kn_per_m, 4),
        "arch_geometry_factor": round(math.pi / 4.0, 4),
    }
