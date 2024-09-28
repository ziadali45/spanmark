"""Vehicle collision with parapets and piers: energy and force.

A barrier earns its keep in the second it is hit. What it must
absorb is kinetic energy at an angle, and what the deck edge
must carry is the lateral share of that impact. These planning
calculations screen containment against the traffic actually
using the bridge; they do not replace crash testing.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.barriers import CONTAINMENT
from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

# Screening impact energy per containment class, kilojoules,
# in the rising order the barrier register already defines.
CONTAINMENT_ENERGY_KJ = {
    "N1": 44.0,
    "N2": 82.0,
    "H1": 127.0,
    "H2": 288.0,
    "H3": 463.0,
    "H4a": 572.0,
    "H4b": 725.0,
}


def impact_energy_kj(*, vehicle_mass_kg: float, speed_kmh: float, angle_deg: float) -> float:
    """Lateral kinetic energy a barrier must redirect or absorb.

    Only the velocity component toward the barrier counts,
    which is why impact angle matters as much as speed: a
    shallow scrape at highway speed carries less lateral
    energy than a slow square hit.
    """
    mass = require_positive(vehicle_mass_kg, "vehicle_mass_kg", max_value=100_000.0)
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    angle = require_finite_range(angle_deg, "angle_deg", 0.0, 90.0)
    lateral_speed = speed / 3.6 * math.sin(math.radians(angle))
    return round(0.5 * mass * lateral_speed**2 / 1000.0, 2)


def required_containment(energy_kj: float) -> str:
    """Lightest containment class whose screened energy covers it."""
    energy = require_finite_range(energy_kj, "energy_kj", 0.0, 100_000.0)
    for name, capacity in CONTAINMENT_ENERGY_KJ.items():
        if energy <= capacity:
            return name
    return "above_H4b"


def pier_impact_force_kn(
    *,
    vehicle_mass_kg: float,
    speed_kmh: float,
    crush_distance_m: float,
) -> float:
    """Average force of a vehicle stopping against a pier.

    Energy over crush distance: a stiff pier that stops a
    truck in half a metre feels forces no ordinary load case
    approaches, which is why protection or setback, not pier
    strength alone, is the usual answer.
    """
    mass = require_positive(vehicle_mass_kg, "vehicle_mass_kg", max_value=100_000.0)
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    crush = require_positive(crush_distance_m, "crush_distance_m", max_value=10.0)
    energy_j = 0.5 * mass * (speed / 3.6) ** 2
    return round(energy_j / crush / 1000.0, 2)


def collision_assessment(
    *,
    vehicle_mass_kg: float,
    speed_kmh: float,
    angle_deg: float,
    installed_containment: str,
    pier_capacity_kn: float,
    crush_distance_m: float,
) -> dict[str, Any]:
    """Screen barrier containment and pier force together.

    The barrier is judged on lateral energy, the pier on the
    square hit that reaches it if the barrier is breached or
    absent; a bridge can pass one and fail the other.
    """
    energy = impact_energy_kj(
        vehicle_mass_kg=vehicle_mass_kg, speed_kmh=speed_kmh, angle_deg=angle_deg
    )
    required = required_containment(energy)
    if installed_containment not in CONTAINMENT:
        raise ValidationError(f"installed_containment must be one of: {', '.join(CONTAINMENT)}")
    installed_capacity = CONTAINMENT_ENERGY_KJ[installed_containment]
    force = pier_impact_force_kn(
        vehicle_mass_kg=vehicle_mass_kg, speed_kmh=speed_kmh, crush_distance_m=crush_distance_m
    )
    capacity = require_positive(pier_capacity_kn, "pier_capacity_kn", max_value=1_000_000.0)
    barrier_ok = energy <= installed_capacity
    pier_ok = force <= capacity
    if barrier_ok and pier_ok:
        state = "acceptable"
    elif not barrier_ok and not pier_ok:
        state = "barrier_and_pier_deficient"
    elif not barrier_ok:
        state = "containment_deficient"
    else:
        state = "pier_deficient"
    return {
        "impact_energy_kj": energy,
        "required_containment": required,
        "installed_containment": installed_containment,
        "pier_impact_force_kn": force,
        "pier_capacity_kn": capacity,
        "state": state,
    }
