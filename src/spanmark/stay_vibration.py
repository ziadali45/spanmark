"""Stay cable vibration: rain-wind, galloping, and damping.

Long stays are light, smooth, and barely damped, so wind
finds them easily: rivulets running down the sheath in
rain trigger large oscillations at ordinary wind speeds,
and dry galloping follows when ice or wake changes the
section shape. The Scruton number states how much mass
and damping stand against the aerodynamic force.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Scruton number below this, rain-wind vibration is
# expected without surface treatment or dampers.
SCRUTON_LIMIT = 10.0
# Amplitude beyond this share of cable diameter fatigues
# anchorages and frightens drivers in equal measure.
AMPLITUDE_RATIO_LIMIT = 1.0


def scruton_number(
    *, mass_per_m_kg: float, log_decrement: float, air_density_kg_m3: float, diameter_m: float
) -> float:
    """Mass-damping parameter against aerodynamic excitation.

    Damping enters as logarithmic decrement because that is
    what a pluck test on the installed cable measures,
    dampers, guides, and all.
    """
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=10_000.0)
    decrement = require_finite_range(log_decrement, "log_decrement", 0.0, 1.0)
    density = require_positive(air_density_kg_m3, "air_density_kg_m3", max_value=2.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=2.0)
    return round(mass * decrement / (density * diameter**2), 3)


def vortex_lock_in_m_s(*, frequency_hz: float, diameter_m: float, strouhal: float) -> float:
    """Wind speed where vortex shedding matches cable frequency."""
    frequency = require_positive(frequency_hz, "frequency_hz", max_value=100.0)
    diameter = require_positive(diameter_m, "diameter_m", max_value=2.0)
    number = require_finite_range(strouhal, "strouhal", 0.05, 0.5)
    return round(frequency * diameter / number, 3)


def stay_vibration_assessment(
    *,
    mass_per_m_kg: float,
    log_decrement: float,
    air_density_kg_m3: float,
    diameter_m: float,
    frequency_hz: float,
    strouhal: float,
    design_wind_m_s: float,
    observed_amplitude_m: float,
) -> dict[str, Any]:
    """Screen a stay against vibration susceptibility.

    Lock-in inside the ordinary wind range matters more
    than lock-in at the design storm: fatigue accumulates
    on the windy Tuesdays, not the hundred-year gust.
    """
    wind = require_positive(design_wind_m_s, "design_wind_m_s", max_value=100.0)
    amplitude = require_finite_range(observed_amplitude_m, "observed_amplitude_m", 0.0, 10.0)
    scruton = scruton_number(
        mass_per_m_kg=mass_per_m_kg,
        log_decrement=log_decrement,
        air_density_kg_m3=air_density_kg_m3,
        diameter_m=diameter_m,
    )
    lock_in = vortex_lock_in_m_s(
        frequency_hz=frequency_hz, diameter_m=diameter_m, strouhal=strouhal
    )
    amplitude_ratio = amplitude / diameter_m
    state = first_failure_state(
        (amplitude_ratio > AMPLITUDE_RATIO_LIMIT, "amplitude_excessive"),
        (scruton < SCRUTON_LIMIT, "damping_inadequate"),
        (5.0 <= lock_in <= wind, "lock_in_within_service_wind"),
        ok_state="acceptable",
    )
    return {
        "scruton_number": scruton,
        "lock_in_speed_m_s": lock_in,
        "amplitude_ratio": round(amplitude_ratio, 4),
        "state": state,
    }


def damper_assessment(
    *,
    cable_length_m: float,
    damper_distance_m: float,
    inherent_log_decrement: float,
    damper_log_decrement: float,
    required_log_decrement: float,
    damper_stroke_mm: float,
    expected_amplitude_mm: float,
) -> dict[str, Any]:
    """Screen external viscous dampers on stay cables.

    A damper too close to the anchorage moves too
    little to dissipate; one with short stroke bottoms
    out and becomes a strut that fatigues its bracket.
    """
    length = require_positive(cable_length_m, "cable_length_m", max_value=2_000.0)
    distance = require_positive(damper_distance_m, "damper_distance_m", max_value=2_000.0)
    inherent = require_finite_range(inherent_log_decrement, "inherent_log_decrement", 0.0, 1.0)
    added = require_finite_range(damper_log_decrement, "damper_log_decrement", 0.0, 1.0)
    required = require_positive(required_log_decrement, "required_log_decrement", max_value=1.0)
    stroke = require_positive(damper_stroke_mm, "damper_stroke_mm", max_value=5_000.0)
    amplitude = require_finite_range(expected_amplitude_mm, "expected_amplitude_mm", 0.0, 5_000.0)
    total = inherent + added
    state = first_failure_state(
        (distance / length < 0.02, "damper_too_close_to_anchor"),
        (amplitude > stroke, "damper_stroke_insufficient"),
        (total < required, "damping_still_inadequate"),
        ok_state="acceptable",
    )
    return {"total_log_decrement": round(total, 4), "state": state}
