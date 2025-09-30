"""Rockfall and slope debris screening for bridge approaches.

A block that leaves the cutting arrives at the deck with
the energy of its fall and the bounce of the slope. Catch
fences and ditches are sized on that energy, and their
height on the trajectory, not on hope.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    require_finite_range,
    require_positive,
    state_result,
)


def block_energy_kj(*, block_mass_kg: float, fall_height_m: float) -> float:
    """Kinetic energy of a falling block at deck level."""
    mass = require_positive(block_mass_kg, "block_mass_kg", max_value=1_000_000.0)
    height = require_positive(fall_height_m, "fall_height_m", max_value=1_000.0)
    return round(mass * GRAVITY_M_S2 * height / 1000.0, 2)


def impact_velocity_m_s(*, fall_height_m: float) -> float:
    """Free-fall velocity from the stated height."""
    height = require_positive(fall_height_m, "fall_height_m", max_value=1_000.0)
    return round(math.sqrt(2.0 * GRAVITY_M_S2 * height), 2)


def fence_assessment(
    *,
    block_mass_kg: float,
    fall_height_m: float,
    fence_capacity_kj: float,
    fence_height_m: float,
    bounce_height_m: float,
) -> dict[str, Any]:
    """Screen a catch fence on energy and trajectory height.

    A fence strong enough for the block but shorter than
    its bounce is a hurdle, not a barrier; both checks bind.
    """
    capacity = require_positive(fence_capacity_kj, "fence_capacity_kj", max_value=100_000.0)
    height = require_positive(fence_height_m, "fence_height_m", max_value=20.0)
    bounce = require_finite_range(bounce_height_m, "bounce_height_m", 0.0, 50.0)
    energy = block_energy_kj(block_mass_kg=block_mass_kg, fall_height_m=fall_height_m)
    if energy > capacity:
        state = "fence_energy_exceeded"
    elif bounce > height:
        state = "fence_overtopped"
    elif energy > 0.8 * capacity:
        state = "fence_margin_low"
    else:
        state = "acceptable"
    return state_result(
        state,
        block_energy_kj=energy,
        impact_velocity_m_s=impact_velocity_m_s(fall_height_m=fall_height_m),
    )
