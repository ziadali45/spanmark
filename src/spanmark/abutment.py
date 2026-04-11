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


def bearing_pressure(
    *,
    vertical_load_kn_per_m: float,
    foundation_width_m: float,
    eccentricity_m: float,
    allowable_pressure_kpa: float,
) -> dict[str, Any]:
    """Foundation bearing pressure with eccentric load.

    Earth thrust shifts the resultant toward the toe;
    pressure concentrates there and can lift the heel.
    Maximum pressure and contact length state whether
    the foundation sits or rocks.
    """
    if vertical_load_kn_per_m <= 0.0:
        raise ValidationError("vertical load must be positive")
    if foundation_width_m <= 0.0:
        raise ValidationError("foundation width must be positive")
    if allowable_pressure_kpa <= 0.0:
        raise ValidationError("allowable pressure must be positive")
    average = vertical_load_kn_per_m / foundation_width_m
    if abs(eccentricity_m) <= foundation_width_m / 6.0:
        max_pressure = average * (1.0 + 6.0 * abs(eccentricity_m) / foundation_width_m)
        contact_length = foundation_width_m
        state = "full_contact_bearing"
    else:
        contact_length = 3.0 * (foundation_width_m / 2.0 - abs(eccentricity_m))
        if contact_length <= 0.0:
            return {
                "state": "resultant_outside_foundation",
                "average_pressure_kpa": round(average, 4),
                "max_pressure_kpa": None,
                "contact_length_m": 0.0,
            }
        max_pressure = 2.0 * vertical_load_kn_per_m / contact_length
        state = "partial_contact_heel_lift"
    if max_pressure > allowable_pressure_kpa:
        state = "bearing_pressure_excessive"
    return {
        "state": state,
        "average_pressure_kpa": round(average, 4),
        "max_pressure_kpa": round(max_pressure, 4),
        "contact_length_m": round(contact_length, 4),
        "utilisation": round(max_pressure / allowable_pressure_kpa, 4),
    }
