"""Wind actions on the deck: pressure, vortex shedding, flutter.

A long deck is a wing that never asked to fly. Steady wind loads
it sideways, vortices shed from its edges can lock onto a natural
frequency and shake it at modest speeds, and at high speed the
motion itself extracts energy from the flow until flutter grows
without bound. These planning calculations state their constants
plainly; they screen a deck for a wind-tunnel study, they do not
replace one.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    GRAVITY_M_S2,
    require_finite_range,
    require_positive,
    utilisation_state,
)

AIR_DENSITY_KG_M3 = 1.225
# Strouhal number for a bluff deck section: shedding frequency is
# this share of wind speed over deck depth, near enough for the
# lock-in screening a maintenance engineer actually runs.
STROUHAL_NUMBER = 0.15
# Flutter margin below this ratio of critical to design speed is
# where section shape and damping stop being academic questions.
FLUTTER_MARGIN_ALERT = 1.5
# Scruton number below this marks a deck light and lightly damped
# enough that vortex excitation deserves its own investigation.
SCRUTON_ALERT = 10.0


def dynamic_pressure_pa(wind_speed_m_s: float, air_density: float = AIR_DENSITY_KG_M3) -> float:
    """Stagnation pressure of the wind, in pascals."""
    speed = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 90.0)
    density = require_positive(air_density, "air_density", max_value=2.0)
    return round(0.5 * density * speed**2, 2)


def gust_speed_m_s(mean_speed_m_s: float, gust_factor: float) -> float:
    """Short-duration gust speed from the mean hourly speed.

    Bearings, barriers, and vehicles feel the gust, not the mean,
    so load checks that start from a mean speed must scale it
    before any pressure is computed from it.
    """
    mean = require_finite_range(mean_speed_m_s, "mean_speed_m_s", 0.0, 90.0)
    factor = require_finite_range(gust_factor, "gust_factor", 1.0, 2.5)
    return round(mean * factor, 2)


def deck_wind_load_kn_per_m(
    wind_speed_m_s: float, deck_depth_m: float, drag_coefficient: float
) -> float:
    """Steady lateral wind load per metre of deck, in kilonewtons.

    The exposed depth includes parapets and any vehicle screen,
    because the wind cannot tell structure from furniture; the
    caller passes the full silhouette the flow actually meets.
    """
    depth = require_positive(deck_depth_m, "deck_depth_m", max_value=30.0)
    coefficient = require_positive(drag_coefficient, "drag_coefficient", max_value=3.0)
    pressure = dynamic_pressure_pa(wind_speed_m_s)
    return round(pressure * depth * coefficient / 1000.0, 3)


def vortex_shedding_hz(wind_speed_m_s: float, deck_depth_m: float) -> float:
    """Frequency at which vortices leave the deck edges, in hertz."""
    speed = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 90.0)
    depth = require_positive(deck_depth_m, "deck_depth_m", max_value=30.0)
    return round(STROUHAL_NUMBER * speed / depth, 4)


def lock_in_speed_m_s(natural_frequency_hz: float, deck_depth_m: float) -> float:
    """Wind speed where shedding meets a natural frequency.

    Near this speed the wake stops following the wind and starts
    following the deck, amplitude grows, and fatigue details pay
    for a resonance the steady-load check never mentions.
    """
    frequency = require_positive(natural_frequency_hz, "natural_frequency_hz", max_value=20.0)
    depth = require_positive(deck_depth_m, "deck_depth_m", max_value=30.0)
    return round(frequency * depth / STROUHAL_NUMBER, 2)


def scruton_number(mass_per_m_kg: float, log_decrement: float, deck_width_m: float) -> float:
    """Mass-damping parameter governing vortex response amplitude.

    Defined here as mass times logarithmic decrement over air
    density times deck width squared; heavier, better-damped
    decks score higher and shake less for the same wake.
    """
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=1_000_000.0)
    decrement = require_finite_range(log_decrement, "log_decrement", 0.0, 1.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=80.0)
    return round(mass * decrement / (AIR_DENSITY_KG_M3 * width**2), 2)


def vehicle_overturning_ratio(
    *,
    wind_speed_m_s: float,
    vehicle_height_m: float,
    vehicle_length_m: float,
    vehicle_mass_kg: float,
    track_width_m: float,
) -> float:
    """Wind overturning moment over the restoring weight moment.

    A ratio approaching one means the gust is close to lifting
    the windward wheels of a high-sided vehicle; bridge wind
    restrictions for such vehicles are set from exactly this
    balance, with the side area taken as height times length.
    """
    height = require_positive(vehicle_height_m, "vehicle_height_m", max_value=6.0)
    length = require_positive(vehicle_length_m, "vehicle_length_m", max_value=30.0)
    mass = require_positive(vehicle_mass_kg, "vehicle_mass_kg", max_value=100_000.0)
    track = require_positive(track_width_m, "track_width_m", max_value=4.0)
    side_force_n = dynamic_pressure_pa(wind_speed_m_s) * height * length
    overturning = side_force_n * height / 2.0
    restoring = mass * GRAVITY_M_S2 * track / 2.0
    return round(overturning / restoring, 3)


def wind_assessment(
    *,
    design_wind_speed_m_s: float,
    deck_depth_m: float,
    deck_width_m: float,
    drag_coefficient: float,
    natural_frequency_hz: float,
    mass_per_m_kg: float,
    log_decrement: float,
    critical_flutter_speed_m_s: float,
) -> dict[str, Any]:
    """Screen one deck section against the three wind failure modes.

    Steady load, vortex lock-in inside the operating wind range,
    and flutter margin are judged together because the remedy
    differs for each: strength, damping or fairings, and section
    shape respectively. The worst mode names the state.
    """
    design = require_finite_range(design_wind_speed_m_s, "design_wind_speed_m_s", 0.0, 90.0)
    flutter = require_positive(
        critical_flutter_speed_m_s, "critical_flutter_speed_m_s", max_value=200.0
    )
    margin = flutter / design if design > 0 else math.inf
    lock_in = lock_in_speed_m_s(natural_frequency_hz, deck_depth_m)
    scruton = scruton_number(mass_per_m_kg, log_decrement, deck_width_m)
    if margin < FLUTTER_MARGIN_ALERT:
        state = "flutter_margin_low"
    elif lock_in <= design and scruton < SCRUTON_ALERT:
        state = "vortex_lock_in_risk"
    elif lock_in <= design:
        state = "vortex_lock_in_damped"
    else:
        state = "acceptable"
    return {
        "dynamic_pressure_pa": dynamic_pressure_pa(design),
        "deck_load_kn_per_m": deck_wind_load_kn_per_m(design, deck_depth_m, drag_coefficient),
        "shedding_hz_at_design": vortex_shedding_hz(design, deck_depth_m),
        "lock_in_speed_m_s": lock_in,
        "scruton_number": scruton,
        "flutter_margin": round(margin, 3) if math.isfinite(margin) else None,
        "state": state,
    }


def turbulence_intensity(*, mean_speed_m_s: float, gust_speed_m_s_value: float) -> float:
    """Gustiness of the wind climate at deck level.

    The share by which gusts exceed the mean; open water and
    hill crests gust harder than sheltered valleys, and the
    buffeting load follows the gusts, not the mean.
    """
    mean = require_positive(mean_speed_m_s, "mean_speed_m_s", max_value=100.0)
    gust = require_positive(gust_speed_m_s_value, "gust_speed_m_s", max_value=150.0)
    if gust < mean:
        raise ValidationError("gust_speed_m_s must not be below mean_speed_m_s")
    return round((gust - mean) / mean, 4)


def buffeting_assessment(
    *,
    mean_speed_m_s: float,
    gust_speed_m_s_value: float,
    deck_depth_m: float,
    drag_coefficient: float,
    design_load_kn_per_m: float,
) -> dict[str, Any]:
    """Screen gust buffeting load against the design wind load.

    Load follows speed squared, so a gust factor of 1.4 is a
    load factor near 2; screening on mean speed alone halves
    the real demand on the parapets and hangers.
    """
    intensity = turbulence_intensity(
        mean_speed_m_s=mean_speed_m_s, gust_speed_m_s_value=gust_speed_m_s_value
    )
    design = require_positive(design_load_kn_per_m, "design_load_kn_per_m", max_value=10_000.0)
    gust_load = deck_wind_load_kn_per_m(gust_speed_m_s_value, deck_depth_m, drag_coefficient)
    utilisation = gust_load / design
    state = utilisation_state(
        utilisation, over_state="gust_load_exceeds_design", low_margin_state="gust_margin_low"
    )
    return {
        "turbulence_intensity": intensity,
        "gust_load_kn_per_m": gust_load,
        "design_load_kn_per_m": design,
        "utilisation": round(utilisation, 4),
        "state": state,
    }


# Gust speed bands for traffic restriction on exposed decks,
# metres per second: high-sided vehicles first, then all.
RESTRICT_HIGH_SIDED_M_S = 20.0
CLOSE_ALL_M_S = 30.0


def traffic_restriction_assessment(*, gust_speed_m_s: float) -> dict[str, Any]:
    """Screen gust speed against deck traffic restrictions.

    Restrictions are set on gusts, not means, because the
    vehicle that overturns meets the gust, not the average
    of the hour it crossed in.
    """
    gust = require_finite_range(gust_speed_m_s, "gust_speed_m_s", 0.0, 100.0)
    if gust >= CLOSE_ALL_M_S:
        state = "close_all_traffic"
    elif gust >= RESTRICT_HIGH_SIDED_M_S:
        state = "restrict_high_sided"
    else:
        state = "open"
    return {"gust_speed_m_s": gust, "state": state}
