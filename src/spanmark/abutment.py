"""Abutments: where the bridge meets the earth.

Abutments carry deck reactions into the ground
while holding back approach fill. Earth pressure,
bearing pressure, and settlement decide whether
the joint at the bridge end stays a joint or
becomes a bump every vehicle feels.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def earth_pressure(
    *,
    retained_height_m: float,
    soil_density_kn_m3: float = 19.0,
    friction_angle_deg: float = 30.0,
    surcharge_kpa: float = 10.0,
) -> dict[str, Any]:
    """Active earth pressure thrust on an abutment wall.

    Retained fill pushes with a triangular pressure
    distribution plus uniform surcharge from traffic;
    thrust and its line of action size the wall and
    its foundation against sliding and overturning.
    """
    if retained_height_m <= 0.0:
        raise ValidationError("retained height must be positive")
    if soil_density_kn_m3 <= 0.0:
        raise ValidationError("soil density must be positive")
    if not 0.0 < friction_angle_deg < 60.0:
        raise ValidationError("friction angle must be in (0, 60)")
    if surcharge_kpa < 0.0:
        raise ValidationError("surcharge must not be negative")
    phi = math.radians(friction_angle_deg)
    ka = (1.0 - math.sin(phi)) / (1.0 + math.sin(phi))
    soil_thrust = 0.5 * ka * soil_density_kn_m3 * retained_height_m**2
    surcharge_thrust = ka * surcharge_kpa * retained_height_m
    total = soil_thrust + surcharge_thrust
    soil_moment = soil_thrust * retained_height_m / 3.0
    surcharge_moment = surcharge_thrust * retained_height_m / 2.0
    line_of_action = (soil_moment + surcharge_moment) / total
    return {
        "state": "earth_pressure_computed",
        "active_coefficient": round(ka, 4),
        "soil_thrust_kn_per_m": round(soil_thrust, 4),
        "surcharge_thrust_kn_per_m": round(surcharge_thrust, 4),
        "total_thrust_kn_per_m": round(total, 4),
        "line_of_action_m": round(line_of_action, 4),
        "overturning_moment_knm_per_m": round(total * line_of_action, 4),
    }
