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

from spanmark.validation import require_finite_range, require_positive, state_result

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
