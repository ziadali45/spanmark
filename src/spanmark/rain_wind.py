"""Rain-wind induced vibration of stay cables.

Rain rivulets running down a stay cable change its section
every few seconds, and in a narrow wind band the cable
answers with large low-frequency oscillation that fatigues
anchorages. Screening checks wind band, frequency, and
whether surface treatment or dampers are fitted.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)


def _damping(log_decrement: float) -> float:
    """Log decrement of cable damping, bounded once for both stay screens."""
    return require_nonnegative(log_decrement, "log_decrement", max_value=2.0)


# Wind band, metres per second, where rivulets form and
# rain-wind vibration is observed on smooth stays.
BAND_LOW_M_S = 6.0
BAND_HIGH_M_S = 18.0
# Cable frequency above which rain-wind response is rare.
FREQUENCY_LIMIT_HZ = 3.0


def rain_wind_assessment(
    *,
    cable_frequency_hz: float,
    site_wind_m_s: float,
    log_decrement: float,
    surface_treated_share: float,
) -> dict[str, Any]:
    """Judge one stay against rain-wind vibration."""
    frequency = require_positive(cable_frequency_hz, "cable_frequency_hz", max_value=50.0)
    wind = require_positive(site_wind_m_s, "site_wind_m_s", max_value=120.0)
    damping = _damping(log_decrement)
    treated = require_share(surface_treated_share, "surface_treated_share")
    in_band = BAND_LOW_M_S <= wind <= BAND_HIGH_M_S
    susceptible = frequency < FREQUENCY_LIMIT_HZ and treated < 0.5
    state = first_failure_state(
        (in_band and susceptible and damping < 0.01, "rain_wind_risk"),
        (in_band and susceptible, "rain_wind_possible"),
        (susceptible and treated < 0.2, "surface_untreated"),
    )
    return state_result(
        state,
        cable_frequency_hz=frequency,
        site_wind_m_s=wind,
        in_wind_band=in_band,
        log_decrement=damping,
    )


def scruton_damper_requirement(
    *,
    mass_per_m_kg: float,
    cable_diameter_m: float,
    log_decrement: float,
    target_scruton: float,
) -> dict[str, Any]:
    """Scruton number of a stay and the damping it still needs.

    Rain-wind response is governed less by wind speed than
    by how much mass and damping stand against the air the
    cable displaces: the Scruton number states that ratio,
    and inverting it states the log decrement a damper must
    deliver. A heavy cable can be safe untreated where a
    light one of the same diameter is not.
    """
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=10_000.0)
    diameter = require_positive(cable_diameter_m, "cable_diameter_m", max_value=5.0)
    damping = _damping(log_decrement)
    target = require_positive(target_scruton, "target_scruton", max_value=1_000.0)
    air = 1.225 * diameter**2
    scruton = mass * damping / air
    required = target * air / mass
    state = first_failure_state(
        (scruton < 5.0, "scruton_severely_low_damper_essential"),
        (scruton < target, "damper_required_to_reach_target"),
        (damping < 0.005, "inherent_damping_very_low"),
        ok_state="scruton_adequate",
    )
    return state_result(
        state,
        scruton_number=round(scruton, 4),
        required_log_decrement=round(required, 6),
        damping_shortfall=round(max(required - damping, 0.0), 6),
        target_scruton=target,
    )
