"""Deck expansion accommodation screening.

A deck that cannot move will push its abutments, crack its
approach slabs, or tear its joints. The movement budget —
thermal range, shrinkage, creep, and the setting at
installation — decides whether the joint specified can
swallow what the structure will actually do.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.thermal import EXPANSION_PER_C
from spanmark.validation import (
    require_finite_range,
    require_positive,
    utilisation_state,
)

# Steel-deck coefficient from the thermal module; concrete
# decks move a little less, so this screens conservatively.
EXPANSION_COEFFICIENT_PER_C = EXPANSION_PER_C["steel"]


def thermal_movement_mm(
    *,
    deck_length_m: float,
    temperature_range_c: float,
    coefficient_per_c: float = EXPANSION_COEFFICIENT_PER_C,
) -> float:
    """Free thermal movement over the stated temperature range."""
    length = require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)
    swing = require_finite_range(temperature_range_c, "temperature_range_c", 0.0, 120.0)
    coefficient = require_positive(coefficient_per_c, "coefficient_per_c", max_value=30.0e-6)
    return round(length * 1000.0 * coefficient * swing, 2)


def movement_budget_mm(
    *,
    deck_length_m: float,
    temperature_range_c: float,
    shrinkage_microstrain: float,
    creep_microstrain: float,
) -> dict[str, Any]:
    """Total joint movement from temperature and time effects.

    Shrinkage and creep only shorten, so they add to the
    opening the joint must accept on the coldest day; the
    budget is thermal range plus both shortenings.
    """
    length = require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)
    shrinkage = require_finite_range(shrinkage_microstrain, "shrinkage_microstrain", 0.0, 1_000.0)
    creep = require_finite_range(creep_microstrain, "creep_microstrain", 0.0, 1_500.0)
    thermal = thermal_movement_mm(deck_length_m=length, temperature_range_c=temperature_range_c)
    shortening = round(length * (shrinkage + creep) / 1000.0, 2)
    return {
        "thermal_movement_mm": thermal,
        "shortening_mm": shortening,
        "total_movement_mm": round(thermal + shortening, 2),
    }


def preset_gap_mm(
    *,
    total_movement_mm: float,
    installation_temperature_c: float,
    minimum_temperature_c: float,
    maximum_temperature_c: float,
) -> float:
    """Gap to set at installation for the day's temperature.

    Set wide on a cold day and the joint closes up in summer;
    set narrow on a hot day and it over-opens in winter. The
    preset scales the movement by where today sits in the
    design range.
    """
    movement = require_positive(total_movement_mm, "total_movement_mm", max_value=5_000.0)
    install = require_finite_range(
        installation_temperature_c, "installation_temperature_c", -40.0, 60.0
    )
    low = require_finite_range(minimum_temperature_c, "minimum_temperature_c", -60.0, 40.0)
    high = require_finite_range(maximum_temperature_c, "maximum_temperature_c", -20.0, 80.0)
    if high <= low:
        raise ValidationError("maximum_temperature_c must exceed minimum_temperature_c")
    share_hot = (install - low) / (high - low)
    return round(movement * share_hot, 2)


def joint_capacity_assessment(
    *,
    deck_length_m: float,
    temperature_range_c: float,
    shrinkage_microstrain: float,
    creep_microstrain: float,
    joint_capacity_mm: float,
) -> dict[str, Any]:
    """Screen a joint's rated movement against the budget."""
    capacity = require_positive(joint_capacity_mm, "joint_capacity_mm", max_value=5_000.0)
    budget = movement_budget_mm(
        deck_length_m=deck_length_m,
        temperature_range_c=temperature_range_c,
        shrinkage_microstrain=shrinkage_microstrain,
        creep_microstrain=creep_microstrain,
    )
    total = float(budget["total_movement_mm"])
    state = utilisation_state(total / capacity, over_state="joint_over_travelled")
    return {
        **budget,
        "joint_capacity_mm": capacity,
        "state": state,
    }
