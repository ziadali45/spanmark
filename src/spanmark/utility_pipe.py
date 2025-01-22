"""Utility pipes carried across the bridge.

Water and gas mains hitchhike on bridges, hung from
brackets that must take pressure thrust at bends, thermal
expansion the deck imposes, and water hammer when valves
close. Screening thrust, hanger load, and expansion
loop movement names whether the pipe is a passenger or
an uninvited structural member.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    circle_area,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Hanger load beyond this share of bracket capacity leaves
# no room for the ice and debris the pipe collects.
HANGER_SHARE_LIMIT = 0.8


def pressure_thrust_kn(*, pressure_kpa: float, diameter_mm: float, bend_angle_deg: float) -> float:
    """Resultant thrust at a bend from internal pressure.

    Pressure acts on the bore area at both legs of the
    bend; the resultant the thrust block or bracket must
    resist grows with the sine of half the bend angle.
    """
    pressure = require_positive(pressure_kpa, "pressure_kpa", max_value=10_000.0)
    diameter = require_positive(diameter_mm, "diameter_mm", max_value=3_000.0)
    angle = require_finite_range(bend_angle_deg, "bend_angle_deg", 0.0, 180.0)
    area_m2 = circle_area(diameter / 1_000.0)
    return round(2.0 * pressure * area_m2 * math.sin(math.radians(angle / 2.0)), 4)


def thermal_expansion_mm(
    *, length_m: float, temperature_swing_c: float, expansion_per_c: float
) -> float:
    """Free expansion the loop or joint must absorb."""
    length = require_positive(length_m, "length_m", max_value=5_000.0)
    swing = require_positive(temperature_swing_c, "temperature_swing_c", max_value=100.0)
    coefficient = require_positive(expansion_per_c, "expansion_per_c", max_value=0.001)
    return round(length * 1_000.0 * swing * coefficient, 4)


def utility_pipe_assessment(
    *,
    pressure_kpa: float,
    diameter_mm: float,
    bend_angle_deg: float,
    thrust_capacity_kn: float,
    pipe_weight_kn_per_m: float,
    hanger_spacing_m: float,
    hanger_capacity_kn: float,
    length_m: float,
    temperature_swing_c: float,
    expansion_per_c: float,
    loop_capacity_mm: float,
) -> dict[str, Any]:
    """Screen thrust, hangers, and expansion for one crossing."""
    thrust_capacity = require_positive(
        thrust_capacity_kn, "thrust_capacity_kn", max_value=100_000.0
    )
    weight = require_positive(pipe_weight_kn_per_m, "pipe_weight_kn_per_m", max_value=100.0)
    spacing = require_positive(hanger_spacing_m, "hanger_spacing_m", max_value=50.0)
    hanger_capacity = require_positive(hanger_capacity_kn, "hanger_capacity_kn", max_value=10_000.0)
    loop = require_positive(loop_capacity_mm, "loop_capacity_mm", max_value=5_000.0)
    thrust = pressure_thrust_kn(
        pressure_kpa=pressure_kpa, diameter_mm=diameter_mm, bend_angle_deg=bend_angle_deg
    )
    hanger_load = weight * spacing
    expansion = thermal_expansion_mm(
        length_m=length_m,
        temperature_swing_c=temperature_swing_c,
        expansion_per_c=expansion_per_c,
    )
    state = first_failure_state(
        (thrust > thrust_capacity, "thrust_capacity_exceeded"),
        (expansion > loop, "expansion_loop_insufficient"),
        (hanger_load / hanger_capacity > HANGER_SHARE_LIMIT, "hanger_load_high"),
        ok_state="acceptable",
    )
    return {
        "pressure_thrust_kn": thrust,
        "hanger_load_kn": round(hanger_load, 4),
        "thermal_expansion_mm": expansion,
        "state": state,
    }
