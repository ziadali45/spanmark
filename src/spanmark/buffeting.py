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
    require_finite_range,
    require_positive,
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
    intensity = require_finite_range(turbulence_intensity, "turbulence_intensity", 0.0, 1.0)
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
    intensity = require_finite_range(turbulence_intensity, "turbulence_intensity", 0.0, 1.0)
    natural = require_positive(natural_hz, "natural_hz", max_value=50.0)
    damping = require_finite_range(log_decrement, "log_decrement", 0.001, 2.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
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
