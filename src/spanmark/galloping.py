"""Galloping of cables and hangers in steady wind.

An iced or flattened section can extract energy from steady
wind: lift falls as attack angle grows, so vertical motion
feeds itself. Risk turns on the Den Hartog criterion, the
Scruton mass-damping number, and onset speed versus site wind.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

AIR_DENSITY_KG_M3 = 1.225
# Below this Scruton number amplitudes fatigue sockets.
SCRUTON_ALERT = 10.0


def den_hartog_coefficient(*, lift_slope: float, drag_coefficient: float) -> float:
    """Sum whose sign decides aerodynamic stability.

    A circular section keeps the sum positive; an iced crescent
    drives lift slope negative enough to feed oscillation.
    """
    slope = require_finite_range(lift_slope, "lift_slope", -20.0, 20.0)
    drag = require_positive(drag_coefficient, "drag_coefficient", max_value=5.0)
    return round(slope + drag, 4)


def scruton_number(*, mass_per_metre_kg: float, log_decrement: float, diameter_m: float) -> float:
    """Mass-damping parameter weighing cable against air.

    Light, poorly damped cables sit at low Scruton numbers and
    answer gust trains with growing amplitude.
    """
    mass = require_positive(mass_per_metre_kg, "mass_per_metre_kg", max_value=1_000.0)
    decrement = require_positive(log_decrement, "log_decrement", max_value=2.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=5.0)
    return round(mass * decrement / (AIR_DENSITY_KG_M3 * diameter**2), 3)


def onset_wind_speed_m_s(*, frequency_hz: float, diameter_m: float, scruton: float) -> float:
    """Wind speed where galloping amplitude starts to grow.

    Onset rises with frequency, diameter, and Scruton number.
    """
    frequency = require_positive(frequency_hz, "frequency_hz", max_value=50.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=5.0)
    number = require_positive(scruton, "scruton", max_value=10_000.0)
    return round(frequency * diameter * (10.0 + 2.0 * number), 3)


def galloping_assessment(
    *,
    lift_slope: float,
    drag_coefficient: float,
    mass_per_metre_kg: float,
    log_decrement: float,
    diameter_m: float,
    frequency_hz: float,
    site_wind_m_s: float,
) -> dict[str, Any]:
    """Judge one cable against galloping at its site wind.

    Unstable section, windy site, and low mass-damping together
    are the dangerous combination; any leg missing is safer.
    """
    coefficient = den_hartog_coefficient(lift_slope=lift_slope, drag_coefficient=drag_coefficient)
    scruton = scruton_number(
        mass_per_metre_kg=mass_per_metre_kg,
        log_decrement=log_decrement,
        diameter_m=diameter_m,
    )
    onset = onset_wind_speed_m_s(frequency_hz=frequency_hz, diameter_m=diameter_m, scruton=scruton)
    wind = require_positive(site_wind_m_s, "site_wind_m_s", max_value=120.0)
    state = first_failure_state(
        (coefficient < 0 and wind >= onset and scruton < SCRUTON_ALERT, "galloping_risk"),
        (coefficient < 0 and wind >= onset, "galloping_possible"),
        (coefficient < 0, "unstable_section"),
        (scruton < SCRUTON_ALERT, "low_mass_damping"),
    )
    return state_result(
        state,
        den_hartog_coefficient=coefficient,
        scruton_number=scruton,
        onset_wind_m_s=onset,
        site_wind_m_s=wind,
        wind_margin_m_s=round(onset - wind, 3),
    )
