"""Pedestrian parapet and railing screening.

Parapets keep people on the bridge and objects off the road
below. Height, opening size, and climbability are the
screening questions, and they trade against each other: a
tall parapet with wide openings still fails a child.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    state_result,
)

# Minimum parapet heights by use, metres.
MINIMUM_HEIGHT_M = {
    "pedestrian": 1.15,
    "cycle": 1.4,
    "equestrian": 1.8,
    "over_railway": 1.8,
}
# A 100 mm sphere must not pass any opening in infill.
MAXIMUM_OPENING_MM = 100.0


def parapet_assessment(
    *,
    use: str,
    height_m: float,
    largest_opening_mm: float,
    horizontal_rails: int,
) -> dict[str, Any]:
    """Screen parapet height, openings, and climbability.

    Horizontal rails below the top rail are a ladder; more
    than two, or any under a metre, invites climbing whatever
    the height says.
    """
    require_choice(use, "use", MINIMUM_HEIGHT_M)
    height = require_positive(height_m, "height_m", max_value=5.0)
    opening = require_finite_range(largest_opening_mm, "largest_opening_mm", 0.0, 1_000.0)
    rails = require_int_range(horizontal_rails, "horizontal_rails", 0, 20)
    required = MINIMUM_HEIGHT_M[use]
    state = first_failure_state(
        (height < required, "parapet_too_low"),
        (opening > MAXIMUM_OPENING_MM, "openings_too_wide"),
        (rails > 2, "climbable_rails"),
    )
    return state_result(
        state,
        use=use,
        height_m=height,
        required_height_m=required,
        largest_opening_mm=opening,
    )


def parapet_vehicle_containment(
    *,
    vehicle_mass_kg: float,
    speed_kmh: float,
    impact_angle_deg: float,
    parapet_capacity_kn: float,
    deflection_m: float,
    working_width_m: float,
) -> dict[str, Any]:
    """Lateral impact energy a vehicle parapet must absorb.

    Only the sideways share of the vehicle's kinetic energy
    reaches the parapet, set by the impact angle; the force
    is that energy over the deflection the system can use.
    Working width matters beside force: a parapet that
    contains the vehicle by deflecting into the footway has
    moved the hazard, not removed it.
    """
    mass = require_positive(vehicle_mass_kg, "vehicle_mass_kg", max_value=100_000.0)
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0) / 3.6
    angle = require_finite_range(impact_angle_deg, "impact_angle_deg", 0.0, 90.0)
    capacity = require_positive(parapet_capacity_kn, "parapet_capacity_kn", max_value=100_000.0)
    deflection = require_positive(deflection_m, "deflection_m", max_value=10.0)
    width = require_positive(working_width_m, "working_width_m", max_value=20.0)
    lateral_speed = speed * _sine(angle)
    energy_kj = 0.5 * mass * lateral_speed**2 / 1_000.0
    force_kn = energy_kj / deflection
    state = first_failure_state(
        (force_kn > capacity, "parapet_containment_exceeded"),
        (deflection > width, "deflection_beyond_working_width"),
        (force_kn > 0.85 * capacity, "containment_margin_thin"),
        ok_state="parapet_contains_vehicle",
    )
    return state_result(
        state,
        lateral_speed_m_s=round(lateral_speed, 4),
        impact_energy_kj=round(energy_kj, 3),
        mean_force_kn=round(force_kn, 3),
        containment_utilisation=round(force_kn / capacity, 4),
    )


def _sine(angle_deg: float) -> float:
    """Sine of an angle in degrees, stated once for impact work."""
    return math.sin(math.radians(angle_deg))
