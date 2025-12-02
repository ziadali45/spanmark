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
    GRAVITY_M_S2,
    first_failure_state,
    kmh_to_m_s,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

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
    redirect = require_share(redirective, "redirective")
    energy = kinetic_energy_kj(mass_kg=mass_kg, speed_kmh=speed_kmh)
    deceleration = average_deceleration_g(speed_kmh=speed_kmh, stroke_m=stroke_m)
    state = first_failure_state(
        (energy > capacity, "energy_capacity_exceeded"),
        (backup < hazard, "hazard_wider_than_backup"),
        (deceleration > DECELERATION_LIMIT_G, "deceleration_high"),
        (redirect < 1.0, "not_redirective"),
    )
    return state_result(
        state,
        kinetic_energy_kj=energy,
        average_deceleration_g=deceleration,
    )


# Crash test levels by impact speed, kilometres per hour:
# the level a cushion is certified to is the speed at
# which its ride-down was actually demonstrated.
TEST_LEVEL_SPEED_KMH = (
    ("TL1", 50.0),
    ("TL2", 70.0),
    ("TL3", 100.0),
)


def test_level_adequacy(
    *,
    posted_speed_kmh: float,
    certified_level: str,
    stroke_m: float,
    heavy_vehicle_share: float,
    years_since_installation: float,
    cartridges_damaged_share: float,
) -> dict[str, Any]:
    """Certified test level against the speed traffic actually travels.

    A cushion certified below the posted speed is a
    promise tested at a gentler impact than the road
    delivers, and damaged cartridges spend stroke that
    the next impact needed. Required stroke for the
    deceleration ceiling states the geometry honestly.
    """
    posted = require_positive(posted_speed_kmh, "posted_speed_kmh", max_value=200.0)
    stroke = require_positive(stroke_m, "stroke_m", max_value=50.0)
    heavy = require_share(heavy_vehicle_share, "heavy_vehicle_share")
    age = require_finite_range(years_since_installation, "years_since_installation", 0.0, 100.0)
    damaged = require_share(cartridges_damaged_share, "cartridges_damaged_share")
    certified_speed = 0.0
    level_known = False
    for level_name, level_speed in TEST_LEVEL_SPEED_KMH:
        if certified_level == level_name:
            certified_speed = level_speed
            level_known = True
            break
    velocity = kmh_to_m_s(posted)
    required_stroke_m = velocity * velocity / (2.0 * DECELERATION_LIMIT_G * GRAVITY_M_S2)
    usable_stroke_m = stroke * (1.0 - damaged)
    energy_ratio_at_posted = (posted / certified_speed) ** 2 if certified_speed else 999.0
    cushion_verdict = first_failure_state(
        (not level_known, "certified_level_unknown"),
        (certified_speed < posted, "cushion_underrated_for_posted_speed"),
        (usable_stroke_m < required_stroke_m, "usable_stroke_below_ride_down_need"),
        (damaged >= 0.25, "cartridge_damage_spends_stroke"),
        (age >= 15.0 and heavy >= 0.2, "ageing_cushion_heavy_traffic_review"),
        ok_state="cushion_test_level_adequate",
    )
    cushion_result = state_result(
        cushion_verdict,
        certified_level=certified_level,
        certified_speed_kmh=certified_speed,
        energy_ratio_posted_to_certified=round(energy_ratio_at_posted, 4),
        required_stroke_m=round(required_stroke_m, 3),
        usable_stroke_m=round(usable_stroke_m, 3),
    )
    return cushion_result
