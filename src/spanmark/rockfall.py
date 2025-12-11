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
    first_failure_state,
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
    state = first_failure_state(
        (energy > capacity, "fence_energy_exceeded"),
        (bounce > height, "fence_overtopped"),
        (energy > 0.8 * capacity, "fence_margin_low"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        block_energy_kj=energy,
        impact_velocity_m_s=impact_velocity_m_s(fall_height_m=fall_height_m),
    )


def catch_ditch_capacity(
    *,
    ditch_width_m: float,
    ditch_depth_m: float,
    ditch_length_m: float,
    block_volume_m3: float,
    events_per_year: float,
    cleanout_interval_years: float,
) -> dict[str, Any]:
    """Catch ditch storage against the debris it must swallow.

    A ditch protects only while it has room: each event
    fills it, and a full ditch is a ramp that launches
    the next block onto the deck. Storage against fill
    rate states the cleanout interval the slope actually
    imposes, not the one the programme assumes.
    """
    width = require_positive(ditch_width_m, "ditch_width_m", max_value=50.0)
    depth = require_positive(ditch_depth_m, "ditch_depth_m", max_value=20.0)
    length = require_positive(ditch_length_m, "ditch_length_m", max_value=100_000.0)
    block = require_positive(block_volume_m3, "block_volume_m3", max_value=1_000.0)
    events = require_finite_range(events_per_year, "events_per_year", 0.0, 10_000.0)
    interval = require_positive(cleanout_interval_years, "cleanout_interval_years", max_value=100.0)
    storage_m3 = 0.5 * width * depth * length
    fill_per_year = block * events
    years_to_fill = storage_m3 / fill_per_year if fill_per_year else 999.0
    state = first_failure_state(
        (years_to_fill < interval, "ditch_fills_before_cleanout_ramp_risk"),
        (block > storage_m3, "single_block_exceeds_ditch_storage"),
        (years_to_fill < 2.0 * interval, "ditch_cleanout_margin_thin"),
        ok_state="catch_ditch_capacity_ample",
    )
    return state_result(
        state,
        storage_m3=round(storage_m3, 3),
        fill_m3_per_year=round(fill_per_year, 3),
        years_to_fill=round(years_to_fill, 3),
    )
