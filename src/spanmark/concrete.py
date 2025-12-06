"""Concrete strength gain: maturity, curing, and early loading.

Concrete does not care what the programme says; it gains
strength with time and temperature together. Striking formwork
or loading a deck on calendar age alone, in a cold week, is
how early-age cracking is scheduled. These planning
calculations state their curves plainly.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    lookup_named_row,
    require_finite_range,
    require_positive,
    state_result,
)

# Datum temperature below which hydration effectively stops,
# for the nurse-saul maturity function.
DATUM_TEMPERATURE_C = -10.0
# Reference curing temperature the strength curve is stated at.
REFERENCE_TEMPERATURE_C = 20.0


def maturity_degree_hours(*, temperature_c: float, hours: float) -> float:
    """Nurse-Saul maturity: temperature above datum times time."""
    temperature = require_finite_range(temperature_c, "temperature_c", -30.0, 60.0)
    elapsed = require_finite_range(hours, "hours", 0.0, 100_000.0)
    return round(max(temperature - DATUM_TEMPERATURE_C, 0.0) * elapsed, 2)


def equivalent_age_days(*, temperature_c: float, days: float) -> float:
    """Age at reference temperature with the same maturity.

    A week at 5 C matures concrete like roughly half a week at
    20 C; equivalent age says how much of the curing clock
    actually ran.
    """
    temperature = require_finite_range(temperature_c, "temperature_c", -30.0, 60.0)
    elapsed = require_finite_range(days, "days", 0.0, 10_000.0)
    rate = max(temperature - DATUM_TEMPERATURE_C, 0.0) / (
        REFERENCE_TEMPERATURE_C - DATUM_TEMPERATURE_C
    )
    return round(elapsed * rate, 3)


def strength_ratio(*, equivalent_age_days_value: float, cement_factor: float = 0.25) -> float:
    """Share of 28-day strength reached at an equivalent age.

    The standard exponential gain curve: fast early, flattening
    toward the 28-day value it is defined against.
    """
    age = require_positive(equivalent_age_days_value, "equivalent_age_days", max_value=10_000.0)
    factor = require_finite_range(cement_factor, "cement_factor", 0.1, 0.6)
    return round(math.exp(factor * (1.0 - math.sqrt(28.0 / age))), 4)


def striking_assessment(
    *,
    characteristic_strength_mpa: float,
    required_strength_mpa: float,
    temperature_c: float,
    days_cured: float,
) -> dict[str, Any]:
    """Screen formwork striking or early loading on maturity.

    Required strength is what the operation actually needs
    (self-weight, prestress transfer, construction load); the
    maturity curve says what the concrete has, at the
    temperature it actually cured at.
    """
    characteristic = require_positive(
        characteristic_strength_mpa, "characteristic_strength_mpa", max_value=150.0
    )
    required = require_positive(required_strength_mpa, "required_strength_mpa", max_value=150.0)
    equivalent = equivalent_age_days(temperature_c=temperature_c, days=days_cured)
    achieved = characteristic * strength_ratio(equivalent_age_days_value=max(equivalent, 0.01))
    return state_result(
        "ready" if achieved >= required else "not_ready",
        equivalent_age_days=equivalent,
        achieved_strength_mpa=round(achieved, 2),
        required_strength_mpa=required,
        margin_mpa=round(achieved - required, 2),
    )


# Embodied carbon by binder type, kilograms CO2e per
# kilogram of binder, and the strength factor the slower
# binders pay for their carbon saving at early age.
BINDER_CARBON = (
    ("portland_cement", 0.85, 1.0),
    ("fly_ash_blend", 0.55, 0.9),
    ("slag_blend", 0.45, 0.88),
    ("limestone_blend", 0.65, 0.95),
    ("geopolymer", 0.3, 0.8),
)


def mix_carbon_assessment(
    *,
    binder_type: str,
    binder_kg_per_m3: float,
    concrete_volume_m3: float,
    characteristic_strength_mpa: float,
    required_strength_mpa: float,
    aggregate_transport_km: float,
    carbon_budget_kg: float,
) -> dict[str, Any]:
    """Embodied carbon of a mix against its strength duty.

    Binder is most of concrete's carbon and all of its
    early strength; blends trade one against the other.
    Carbon per cubic metre and for the pour, with the
    strength factor applied, states whether the green mix
    still carries what the deck asks of it.
    """
    binder = require_positive(binder_kg_per_m3, "binder_kg_per_m3", max_value=1_000.0)
    volume = require_positive(concrete_volume_m3, "concrete_volume_m3", max_value=1_000_000.0)
    characteristic = require_positive(
        characteristic_strength_mpa, "characteristic_strength_mpa", max_value=150.0
    )
    required = require_positive(required_strength_mpa, "required_strength_mpa", max_value=150.0)
    transport = require_finite_range(aggregate_transport_km, "aggregate_transport_km", 0.0, 5_000.0)
    budget = require_positive(carbon_budget_kg, "carbon_budget_kg", max_value=1_000_000_000.0)
    (_binder_name, carbon_factor, strength_factor), binder_known = lookup_named_row(
        BINDER_CARBON, binder_type, 0
    )
    binder_carbon_per_m3 = binder * carbon_factor
    transport_carbon_per_m3 = 1.8 * transport / 100.0
    total_per_m3 = binder_carbon_per_m3 + transport_carbon_per_m3 + 12.0
    pour_carbon_kg = total_per_m3 * volume
    effective_strength = characteristic * strength_factor
    mix_state = first_failure_state(
        (not binder_known, "binder_type_unknown_portland_assumed"),
        (effective_strength < required, "effective_strength_below_required"),
        (pour_carbon_kg > budget, "pour_carbon_over_budget"),
        (binder > 450.0, "binder_content_excessive_for_strength"),
        ok_state="mix_carbon_within_budget",
    )
    carbon_verdict = state_result(
        mix_state,
        binder_type=binder_type,
        carbon_kg_per_m3=round(total_per_m3, 2),
        pour_carbon_kg=round(pour_carbon_kg, 2),
        effective_strength_mpa=round(effective_strength, 2),
        carbon_per_mpa_kg=round(total_per_m3 / effective_strength, 3)
        if effective_strength
        else 0.0,
    )
    return carbon_verdict
