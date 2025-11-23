"""Buffeting response of decks and signs in turbulent wind.

Turbulence shakes a deck with gusts at its natural
frequencies; response grows as damping falls and turbulence
intensity rises. Screening estimates peak acceleration and
compares it with comfort and fatigue limits.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_deck_width_m,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Peak acceleration beyond which pedestrians stop trusting
# the deck, metres per second squared.
COMFORT_ALERT_M_S2 = 0.7
# Turbulence intensity beyond which buffeting, not mean
# wind, sizes the fatigue design.
TURBULENCE_ALERT = 0.2


def gust_factor(*, turbulence_intensity: float) -> float:
    """Peak-to-mean wind factor from turbulence intensity."""
    intensity = require_share(turbulence_intensity, "turbulence_intensity")
    return round(1.0 + 3.5 * intensity, 4)


def buffeting_assessment(
    *,
    mean_wind_m_s: float,
    turbulence_intensity: float,
    natural_hz: float,
    log_decrement: float,
    deck_width_m: float,
) -> dict[str, Any]:
    """Judge gust response of one deck or sign structure."""
    wind = require_positive(mean_wind_m_s, "mean_wind_m_s", max_value=120.0)
    intensity = require_share(turbulence_intensity, "turbulence_intensity")
    natural = require_positive(natural_hz, "natural_hz", max_value=50.0)
    damping = require_finite_range(log_decrement, "log_decrement", 0.001, 2.0)
    width = require_deck_width_m(deck_width_m)
    factor = gust_factor(turbulence_intensity=intensity)
    peak_wind = round(wind * factor, 3)
    response = round(0.02 * wind**2 * intensity / (math.sqrt(damping) * width) * natural**0.5, 4)
    state = first_failure_state(
        (response > COMFORT_ALERT_M_S2, "comfort_exceeded"),
        (intensity > TURBULENCE_ALERT and damping < 0.02, "buffeting_fatigue_risk"),
        (intensity > TURBULENCE_ALERT, "turbulence_high"),
    )
    return state_result(
        state,
        gust_factor=factor,
        peak_wind_m_s=peak_wind,
        peak_acceleration_m_s2=response,
    )


def buffeting_fatigue_damage(
    *,
    natural_hz: float,
    windy_hours_per_year: float,
    stress_range_mpa: float,
    reference_stress_mpa: float,
    allowable_cycles: float,
    sn_exponent: float,
) -> dict[str, Any]:
    """Annual fatigue damage from buffeting stress cycles.

    Buffeting damage is counted in millions of small
    cycles, not storms: natural frequency times windy
    hours is the cycle count, and the S-N exponent turns
    a modest stress range into the damage rate that
    decides whether details crack in a decade or a
    century.
    """
    natural = require_positive(natural_hz, "natural_hz", max_value=50.0)
    hours = require_finite_range(windy_hours_per_year, "windy_hours_per_year", 0.0, 8_766.0)
    stress = require_finite_range(stress_range_mpa, "stress_range_mpa", 0.0, 1_000.0)
    reference = require_positive(reference_stress_mpa, "reference_stress_mpa", max_value=1_000.0)
    allowable = require_positive(allowable_cycles, "allowable_cycles", max_value=1e12)
    exponent = require_finite_range(sn_exponent, "sn_exponent", 1.0, 10.0)
    cycles_per_year = natural * 3_600.0 * hours
    damage_per_year = cycles_per_year / allowable * (stress / reference) ** exponent
    life_years = 1.0 / damage_per_year if damage_per_year else 9999.0
    state = first_failure_state(
        (life_years < 25.0, "buffeting_fatigue_life_short"),
        (stress > reference, "stress_range_above_reference_detail"),
        (life_years < 75.0, "buffeting_fatigue_life_watch"),
        ok_state="buffeting_fatigue_life_ample",
    )
    return state_result(
        state,
        cycles_per_year=round(cycles_per_year),
        damage_per_year=round(damage_per_year, 6),
        fatigue_life_years=round(life_years, 2),
    )
