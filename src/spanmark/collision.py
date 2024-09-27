"""Vehicle collision with parapets and piers: energy and force.

A barrier earns its keep in the second it is hit. What it must
absorb is kinetic energy at an angle, and what the deck edge
must carry is the lateral share of that impact. These planning
calculations screen containment against the traffic actually
using the bridge; they do not replace crash testing.
"""

from __future__ import annotations

import math

from spanmark.validation import require_finite_range, require_positive

# Containment classes by impact energy they are screened for,
# kilojoules: normal, high, and very high containment.
CONTAINMENT_ENERGY_KJ = {"N2": 82.0, "H2": 288.0, "H4b": 725.0}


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
