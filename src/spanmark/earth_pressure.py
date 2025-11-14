"""Earth pressure on abutment walls and wing walls.

Soil behind an abutment pushes whether the wall moves or
not; how hard depends on whether the wall yields enough to
reach the active state or stands stiff at rest. Screening
judges thrust against wall weight and sliding resistance.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

SLIDING_ALERT = 1.5


def earth_pressure_assessment(
    *,
    wall_height_m: float,
    soil_unit_weight_kn_m3: float,
    friction_angle_deg: float,
    wall_weight_kn_m: float,
    base_friction_coefficient: float,
) -> dict[str, Any]:
    """Judge active thrust against sliding resistance."""
    height = require_positive(wall_height_m, "wall_height_m", max_value=100.0)
    unit_weight = require_positive(soil_unit_weight_kn_m3, "soil_unit_weight_kn_m3", max_value=30.0)
    angle = require_finite_range(friction_angle_deg, "friction_angle_deg", 0.0, 60.0)
    weight = require_positive(wall_weight_kn_m, "wall_weight_kn_m", max_value=100_000.0)
    friction = require_finite_range(
        base_friction_coefficient, "base_friction_coefficient", 0.0, 1.5
    )
    sine = math.sin(math.radians(angle))
    active = round((1.0 - sine) / (1.0 + sine), 4)
    thrust = round(0.5 * active * unit_weight * height**2, 3)
    sliding = round(weight * friction / thrust, 4) if thrust else 999.0
    state = first_failure_state(
        (sliding < 1.0, "wall_slides"),
        (sliding < SLIDING_ALERT, "sliding_safety_thin"),
    )
    return state_result(
        state,
        active_coefficient=active,
        thrust_kn_m=thrust,
        sliding_safety=sliding,
    )


def surcharge_thrust(
    *,
    wall_height_m: float,
    surcharge_kpa: float,
    friction_angle_deg: float,
    allowable_thrust_kn_m: float,
    wall_weight_kn_m: float,
    base_friction_coefficient: float,
) -> dict[str, Any]:
    """Thrust from traffic surcharge behind an abutment wall.

    Soil thrust grows with depth, but a surcharge on the
    surface presses uniformly over the whole height, so its
    resultant acts at mid-height and overturns harder per
    kilonewton than the triangular soil diagram. Screening
    states the added thrust and moment beside the sliding
    check, because a wall adequate for soil alone can be
    the one traffic pushes over.
    """
    height = require_positive(wall_height_m, "wall_height_m", max_value=100.0)
    surcharge = require_finite_range(surcharge_kpa, "surcharge_kpa", 0.0, 1_000.0)
    angle = require_finite_range(friction_angle_deg, "friction_angle_deg", 0.0, 60.0)
    allowable = require_positive(allowable_thrust_kn_m, "allowable_thrust_kn_m", max_value=1e7)
    weight = require_positive(wall_weight_kn_m, "wall_weight_kn_m", max_value=100_000.0)
    friction = require_finite_range(
        base_friction_coefficient, "base_friction_coefficient", 0.0, 1.5
    )
    sine = math.sin(math.radians(angle))
    active = (1.0 - sine) / (1.0 + sine)
    pressure = active * surcharge
    thrust = pressure * height
    sliding = weight * friction / thrust if thrust else 999.0
    state = first_failure_state(
        (thrust > allowable, "surcharge_thrust_beyond_allowable"),
        (sliding < 1.0, "surcharge_slides_wall"),
        (thrust > 0.85 * allowable, "surcharge_margin_thin"),
        ok_state="surcharge_thrust_workable",
    )
    return state_result(
        state,
        active_coefficient=round(active, 4),
        surcharge_pressure_kpa=round(pressure, 3),
        thrust_kn_m=round(thrust, 3),
        overturning_moment_knm_m=round(thrust * height / 2.0, 3),
        thrust_utilisation=round(thrust / allowable, 4),
        sliding_safety=round(sliding, 4),
    )
