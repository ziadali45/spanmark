"""Integral abutments absorbing thermal movement in soil.

Deleting the expansion joint deletes its maintenance and
hands the movement to the backfill: each summer the deck
pushes the abutment into the soil, each winter it retreats
and soil slumps into the gap, ratcheting earth pressure
toward passive values the wall was never checked for.
Screening movement, passive pressure, and pile bending
names whether integral action is an asset or a slow push.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
)

# Abutment movement beyond this needs compressible
# inclusion behind the wall, not hope and granular fill.
MOVEMENT_LIMIT_MM = 40.0


def thermal_movement_mm(
    *, deck_length_m: float, temperature_range_c: float, expansion_per_c: float
) -> float:
    """Movement delivered to one abutment, half the deck total.

    The point of zero movement sits near mid-length for a
    symmetric bridge, so each end travels half the free
    thermal change of the whole deck.
    """
    length = require_positive(deck_length_m, "deck_length_m", max_value=2_000.0)
    swing = require_positive(temperature_range_c, "temperature_range_c", max_value=100.0)
    coefficient = require_positive(expansion_per_c, "expansion_per_c", max_value=0.001)
    return round(length * 1_000.0 * swing * coefficient / 2.0, 3)


def passive_pressure_kpa(
    *, soil_unit_weight_kn_m3: float, wall_height_m: float, friction_angle_deg: float
) -> float:
    """Rankine passive pressure at the base of the backwall."""
    weight = require_positive(soil_unit_weight_kn_m3, "soil_unit_weight_kn_m3", max_value=30.0)
    height = require_positive(wall_height_m, "wall_height_m", max_value=30.0)
    angle = require_finite_range(friction_angle_deg, "friction_angle_deg", 0.0, 50.0)
    coefficient = (1.0 + math.sin(math.radians(angle))) / (1.0 - math.sin(math.radians(angle)))
    return round(coefficient * weight * height, 3)


def integral_assessment(
    *,
    deck_length_m: float,
    temperature_range_c: float,
    expansion_per_c: float,
    soil_unit_weight_kn_m3: float,
    wall_height_m: float,
    friction_angle_deg: float,
    wall_capacity_kpa: float,
    pile_diameter_mm: float,
    pile_flexible_length_m: float,
) -> dict[str, Any]:
    """Screen movement, earth pressure, and pile flexure.

    Pile bending strain from imposed head displacement
    over the flexible length is the quiet check: piles
    yield in bending long before the wall complains.
    """
    capacity = require_positive(wall_capacity_kpa, "wall_capacity_kpa", max_value=10_000.0)
    diameter = require_positive(pile_diameter_mm, "pile_diameter_mm", max_value=3_000.0)
    flexible = require_positive(pile_flexible_length_m, "pile_flexible_length_m", max_value=50.0)
    movement = thermal_movement_mm(
        deck_length_m=deck_length_m,
        temperature_range_c=temperature_range_c,
        expansion_per_c=expansion_per_c,
    )
    pressure = passive_pressure_kpa(
        soil_unit_weight_kn_m3=soil_unit_weight_kn_m3,
        wall_height_m=wall_height_m,
        friction_angle_deg=friction_angle_deg,
    )
    pile_strain = 3.0 * movement * diameter / (flexible * 1_000.0) ** 2
    state = first_failure_state(
        (movement > MOVEMENT_LIMIT_MM, "movement_excessive"),
        (pressure > capacity, "passive_pressure_exceeded"),
        (pile_strain > 0.002, "pile_bending_yield"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        abutment_movement_mm=movement,
        passive_pressure_kpa=pressure,
        pile_bending_strain=round(pile_strain, 6),
    )


def ratcheting_soil_assessment(
    *,
    cycles: int,
    movement_per_cycle_mm: float,
    densification_share: float,
    void_depth_mm: float,
    slab_length_m: float,
    settlement_limit_mm: float,
) -> dict[str, Any]:
    """Screen soil ratcheting behind integral abutments.

    Each thermal cycle pushes soil denser against the
    wall and leaves a void as it retreats; the approach
    slab bridges a growing hollow until it cracks over
    the bump it was built to hide.
    """
    count = require_count(cycles, "cycles", max_count=100_000, min_count=0)
    movement = require_positive(movement_per_cycle_mm, "movement_per_cycle_mm", max_value=500.0)
    share = require_finite_range(densification_share, "densification_share", 0.0, 1.0)
    void = require_finite_range(void_depth_mm, "void_depth_mm", 0.0, 5_000.0)
    slab = require_positive(slab_length_m, "slab_length_m", max_value=100.0)
    limit = require_positive(settlement_limit_mm, "settlement_limit_mm", max_value=5_000.0)
    accumulated = count * movement * share
    state = first_failure_state(
        (void > limit, "void_settlement_excessive"),
        (accumulated > slab * 100.0, "ratcheting_accumulation_high"),
        (share > 0.5, "densification_share_high"),
        ok_state="acceptable",
    )
    return state_result(state, accumulated_movement_mm=round(accumulated, 4))
