"""Vortex shedding from cables, hangers, and sign posts.

Wind past a cylinder sheds alternating vortices; when the
shedding frequency meets a natural frequency the member
locks in and oscillates across the wind. Screening finds
the critical wind speed for each mode and judges damping.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Strouhal number for a circular cylinder in the usual
# Reynolds range of bridge cables and posts.
STROUHAL = 0.2
# Log decrement below which lock-in amplitudes fatigue
# sockets, welds, and clamp bolts.
DAMPING_ALERT = 0.01


def shedding_frequency_hz(*, wind_m_s: float, diameter_m: float) -> float:
    """Vortex shedding frequency at one wind speed."""
    wind = require_positive(wind_m_s, "wind_m_s", max_value=120.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=5.0)
    return round(STROUHAL * wind / diameter, 4)


def critical_wind_m_s(*, natural_hz: float, diameter_m: float) -> float:
    """Wind speed where shedding meets the natural frequency."""
    natural = require_positive(natural_hz, "natural_hz", max_value=100.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=5.0)
    return round(natural * diameter / STROUHAL, 3)


def vortex_assessment(
    *,
    natural_hz: float,
    diameter_m: float,
    log_decrement: float,
    site_wind_m_s: float,
) -> dict[str, Any]:
    """Judge lock-in risk at the winds the site actually sees.

    Critical speeds in the everyday wind band with light
    damping are the fatigue case; a critical speed only in
    rare storms, or heavy damping, keeps it a nuisance.
    """
    critical = critical_wind_m_s(natural_hz=natural_hz, diameter_m=diameter_m)
    damping = require_finite_range(log_decrement, "log_decrement", 0.0, 2.0)
    wind = require_positive(site_wind_m_s, "site_wind_m_s", max_value=120.0)
    everyday = 3.0 <= critical <= 15.0
    state = first_failure_state(
        (everyday and damping < DAMPING_ALERT, "lock_in_fatigue_risk"),
        (everyday, "lock_in_everyday_wind"),
        (critical <= wind and damping < DAMPING_ALERT, "lock_in_possible"),
    )
    return state_result(
        state,
        critical_wind_m_s=critical,
        shedding_at_site_hz=shedding_frequency_hz(wind_m_s=wind, diameter_m=diameter_m),
        log_decrement=damping,
    )
