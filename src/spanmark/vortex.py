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
    require_diameter_m,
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
    diameter = require_diameter_m(diameter_m)
    return round(STROUHAL * wind / diameter, 4)


def critical_wind_m_s(*, natural_hz: float, diameter_m: float) -> float:
    """Wind speed where shedding meets the natural frequency."""
    natural = require_positive(natural_hz, "natural_hz", max_value=100.0)
    diameter = require_diameter_m(diameter_m)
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


def scruton_amplitude(
    *,
    mass_per_length_kg_m: float,
    log_decrement: float,
    diameter_m: float,
    air_density_kg_m3: float,
    allowable_amplitude_share: float,
) -> dict[str, Any]:
    """Lock-in amplitude from the Scruton number of a cable or post.

    Damping alone does not decide lock-in amplitude; mass
    against the air it displaces does. The Scruton number
    combines both, and amplitude falls as it rises — a
    light, lightly damped hanger is the member that
    dances, however sound its static design.
    """
    mass = require_positive(mass_per_length_kg_m, "mass_per_length_kg_m", max_value=100_000.0)
    damping = require_finite_range(log_decrement, "log_decrement", 0.0, 2.0)
    diameter = require_diameter_m(diameter_m)
    density = require_positive(air_density_kg_m3, "air_density_kg_m3", max_value=10.0)
    allowable = require_positive(
        allowable_amplitude_share, "allowable_amplitude_share", max_value=10.0
    )
    scruton = mass * damping / (density * diameter**2)
    amplitude_share = 1.0 / scruton if scruton else 999.0
    amplitude_mm = amplitude_share * diameter * 1_000.0
    state = first_failure_state(
        (amplitude_share > allowable, "lock_in_amplitude_beyond_allowable"),
        (scruton < 5.0, "scruton_number_low_damper_needed"),
        (amplitude_share > 0.8 * allowable, "lock_in_amplitude_margin_thin"),
        ok_state="lock_in_amplitude_workable",
    )
    return state_result(
        state,
        scruton_number=round(scruton, 4),
        amplitude_share_of_diameter=round(amplitude_share, 4),
        amplitude_mm=round(amplitude_mm, 3),
    )
