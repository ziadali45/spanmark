"""Crash cushions shielding pier noses and barrier ends.

A cushion trades a controlled crush for a sudden stop:
vehicle kinetic energy is absorbed over the stroke of
cartridges or sand barrels, and the average deceleration
over that stroke decides occupant outcome. Screening
energy, stroke, and deceleration names whether the
cushion is a safety device or a ramp.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    kmh_to_m_s,
    require_finite_range,
    require_positive,
)

GRAVITY_M_S2 = 9.81

# Average deceleration ceiling in g for a survivable
# ride-down; peaks run higher than the average.
DECELERATION_LIMIT_G = 12.0


def kinetic_energy_kj(*, mass_kg: float, speed_kmh: float) -> float:
    """Vehicle kinetic energy the cushion must absorb."""
    mass = require_positive(mass_kg, "mass_kg", max_value=100_000.0)
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    velocity = kmh_to_m_s(speed)
    return round(0.5 * mass * velocity * velocity / 1_000.0, 4)


def average_deceleration_g(*, speed_kmh: float, stroke_m: float) -> float:
    """Mean deceleration over the available crush stroke.

    Short cushions stop vehicles hard even when they
    absorb the energy; stroke length, not strength, is
    what keeps deceleration survivable.
    """
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    stroke = require_positive(stroke_m, "stroke_m", max_value=50.0)
    velocity = kmh_to_m_s(speed)
    return round(velocity * velocity / (2.0 * stroke) / GRAVITY_M_S2, 4)


def crash_cushion_assessment(
    *,
    mass_kg: float,
    speed_kmh: float,
    stroke_m: float,
    energy_capacity_kj: float,
    backup_width_m: float,
    hazard_width_m: float,
    redirective: float,
) -> dict[str, Any]:
    """Screen energy, deceleration, and hazard coverage."""
    capacity = require_positive(energy_capacity_kj, "energy_capacity_kj", max_value=100_000.0)
    backup = require_positive(backup_width_m, "backup_width_m", max_value=20.0)
    hazard = require_positive(hazard_width_m, "hazard_width_m", max_value=20.0)
    redirect = require_finite_range(redirective, "redirective", 0.0, 1.0)
    energy = kinetic_energy_kj(mass_kg=mass_kg, speed_kmh=speed_kmh)
    deceleration = average_deceleration_g(speed_kmh=speed_kmh, stroke_m=stroke_m)
    state = first_failure_state(
        (energy > capacity, "energy_capacity_exceeded"),
        (backup < hazard, "hazard_wider_than_backup"),
        (deceleration > DECELERATION_LIMIT_G, "deceleration_high"),
        (redirect < 1.0, "not_redirective"),
        ok_state="acceptable",
    )
    return {
        "kinetic_energy_kj": energy,
        "average_deceleration_g": deceleration,
        "state": state,
    }
