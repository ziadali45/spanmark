"""Vehicle fire under or on the deck: heat and strength loss.

A tanker fire is the load case nobody schedules. Steel keeps
most of its strength to about 400 C and then gives it up
quickly, so the screening question is how hot the member gets
and how much strength remains when the fire brigade arrives.
These planning calculations state their curves plainly; they
screen a fire scenario, they do not replace fire engineering.
"""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Ambient temperature the fire curves rise from, in Celsius.
AMBIENT_C = 20.0
# Steel temperature above which strength loss accelerates and
# unprotected members stop being a screening question.
STEEL_CRITICAL_C = 550.0


def hydrocarbon_fire_c(minutes: float) -> float:
    """Gas temperature of a hydrocarbon pool fire over time.

    The standard curve climbs past 900 C inside ten minutes,
    far faster than a building fire, which is why a fuel
    spill under a deck is treated differently from a vehicle
    fire on it.
    """
    elapsed = require_finite_range(minutes, "minutes", 0.0, 240.0)
    rise = 1.0 - 0.325 * math.exp(-0.167 * elapsed) - 0.675 * math.exp(-2.5 * elapsed)
    return round(AMBIENT_C + 1080.0 * rise, 2)


def cellulosic_fire_c(minutes: float) -> float:
    """Gas temperature of an ordinary combustible fire over time.

    Timber, tyres, and cargo follow the slower logarithmic
    curve; the contrast with the hydrocarbon curve is the
    difference between protecting for minutes and for an hour.
    """
    elapsed = require_finite_range(minutes, "minutes", 0.0, 480.0)
    return round(AMBIENT_C + 345.0 * math.log10(8.0 * elapsed + 1.0), 2)


# Fire scenario curves by kind; the assessment dispatches
# through this table so a new scenario is one entry.
FIRE_CURVES = {
    "hydrocarbon": hydrocarbon_fire_c,
    "cellulosic": cellulosic_fire_c,
}


def steel_strength_retained_pct(temperature_c: float) -> float:
    """Share of ambient yield strength steel keeps when hot.

    Full strength to 400 C, then a steep fall through half
    strength near 600 C to a tenth at 800 C, interpolated
    between the standard anchor points.
    """
    temperature = require_finite_range(temperature_c, "temperature_c", 0.0, 1_200.0)
    anchors = ((400.0, 100.0), (500.0, 78.0), (600.0, 47.0), (700.0, 23.0), (800.0, 11.0))
    if temperature <= anchors[0][0]:
        return 100.0
    for (low_t, low_s), (high_t, high_s) in pairwise(anchors):
        if temperature <= high_t:
            share = (temperature - low_t) / (high_t - low_t)
            return round(low_s + share * (high_s - low_s), 2)
    return 11.0


# Lumped heating: a member chases gas temperature with a time
# constant set by its section factor (exposed surface over
# volume). Thin bracing chases fast; a massive girder lags.
STEEL_DENSITY_KG_M3 = 7850.0
STEEL_SPECIFIC_HEAT_J_KG_K = 600.0
HEAT_TRANSFER_W_M2_K = 25.0


def member_temperature_c(
    *,
    gas_temperature_c: float,
    minutes: float,
    section_factor_per_m: float,
) -> float:
    """Steel temperature after exposure to a steady gas temperature.

    Exponential approach with the lumped time constant: the
    member never quite reaches the gas, and how close it gets
    in the fire's duration is the whole question.
    """
    gas = require_finite_range(gas_temperature_c, "gas_temperature_c", 0.0, 1_300.0)
    elapsed = require_finite_range(minutes, "minutes", 0.0, 480.0)
    factor = require_positive(section_factor_per_m, "section_factor_per_m", max_value=500.0)
    rate = HEAT_TRANSFER_W_M2_K * factor / (STEEL_DENSITY_KG_M3 * STEEL_SPECIFIC_HEAT_J_KG_K)
    approach = 1.0 - math.exp(-rate * elapsed * 60.0)
    return round(AMBIENT_C + (gas - AMBIENT_C) * approach, 2)


def fire_assessment(
    *,
    fire_kind: str,
    minutes: float,
    section_factor_per_m: float,
    load_ratio: float,
) -> dict[str, Any]:
    """Screen one member in one fire for the stated duration.

    Gas curve, member heating, and retained strength combine
    against the load ratio the member actually carries: a
    lightly loaded girder survives temperatures that drop a
    fully loaded hanger.
    """
    require_choice(fire_kind, "fire_kind", FIRE_CURVES)
    gas = FIRE_CURVES[fire_kind](minutes)
    ratio = require_share(load_ratio, "load_ratio")
    steel = member_temperature_c(
        gas_temperature_c=gas, minutes=minutes, section_factor_per_m=section_factor_per_m
    )
    retained = steel_strength_retained_pct(steel)
    state = first_failure_state(
        (retained / 100.0 < ratio, "strength_insufficient"),
        (steel > STEEL_CRITICAL_C, "critical_temperature_reached"),
        ok_state="survives_screening",
    )
    return state_result(
        state,
        fire_kind=fire_kind,
        gas_temperature_c=gas,
        steel_temperature_c=steel,
        strength_retained_pct=retained,
        load_ratio=ratio,
    )
