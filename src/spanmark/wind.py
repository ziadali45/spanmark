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

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    lookup_table_value,
    require_below,
    require_finite_range,
    require_percent,
    require_positive,
    state_result,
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
    state = first_failure_state(
        (margin < FLUTTER_MARGIN_ALERT, "flutter_margin_low"),
        (lock_in <= design and scruton < SCRUTON_ALERT, "vortex_lock_in_risk"),
        (lock_in <= design, "vortex_lock_in_damped"),
    )
    return state_result(
        state,
        dynamic_pressure_pa=dynamic_pressure_pa(design),
        deck_load_kn_per_m=deck_wind_load_kn_per_m(design, deck_depth_m, drag_coefficient),
        shedding_hz_at_design=vortex_shedding_hz(design, deck_depth_m),
        lock_in_speed_m_s=lock_in,
        scruton_number=scruton,
        flutter_margin=round(margin, 3) if math.isfinite(margin) else None,
    )


def turbulence_intensity(*, mean_speed_m_s: float, gust_speed_m_s_value: float) -> float:
    """Gustiness of the wind climate at deck level.

    The share by which gusts exceed the mean; open water and
    hill crests gust harder than sheltered valleys, and the
    buffeting load follows the gusts, not the mean.
    """
    mean = require_positive(mean_speed_m_s, "mean_speed_m_s", max_value=100.0)
    gust = require_positive(gust_speed_m_s_value, "gust_speed_m_s", max_value=150.0)
    require_below(mean, "mean_speed_m_s", gust, "gust_speed_m_s", allow_equal=True)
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
    return state_result(
        state,
        turbulence_intensity=intensity,
        gust_load_kn_per_m=gust_load,
        design_load_kn_per_m=design,
        utilisation=round(utilisation, 4),
    )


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
    state = first_failure_state(
        (gust >= CLOSE_ALL_M_S, "close_all_traffic"),
        (gust >= RESTRICT_HIGH_SIDED_M_S, "restrict_high_sided"),
        ok_state="open",
    )
    return state_result(state, gust_speed_m_s=gust)


# Wind barrier screen types and the share of free-stream
# gust speed that reaches a high-sided vehicle behind
# them: a solid screen shelters best and loads the deck
# most, which is the trade the porosity exists to soften.
BARRIER_SHELTER_FACTOR = {
    "solid_screen": 0.35,
    "perforated_30pct": 0.55,
    "perforated_50pct": 0.70,
    "louvre_screen": 0.60,
    "open_parapet": 1.0,
}
# Barrier height that shelters a lorry cab and trailer
# side, metres; below it the gust strikes the load.
BARRIER_SHELTER_HEIGHT_M = 3.0


def wind_barrier_assessment(
    *,
    screen_type: str,
    barrier_height_m: float,
    design_gust_m_s: float,
    vehicle_height_m: float,
    barrier_load_capacity_kn_m: float,
    panel_loss_pct: float,
) -> dict[str, Any]:
    """Wind barrier shelter against gust, height, and panel loss.

    The barrier is judged on the gust the vehicle actually
    meets, not the free stream: shelter factor, height
    against the vehicle side, panels already missing, and
    the load the screen itself hands to the parapet.
    """
    factor, known = lookup_table_value(BARRIER_SHELTER_FACTOR, screen_type, "open_parapet")
    height = require_finite_range(barrier_height_m, "barrier_height_m", 0.0, 20.0)
    gust = require_finite_range(design_gust_m_s, "design_gust_m_s", 0.0, 100.0)
    vehicle = require_positive(vehicle_height_m, "vehicle_height_m", max_value=10.0)
    capacity = require_positive(
        barrier_load_capacity_kn_m, "barrier_load_capacity_kn_m", max_value=1_000.0
    )
    loss = require_percent(panel_loss_pct, "panel_loss_pct")
    height_share = min(height / vehicle, 1.0)
    effective_factor = 1.0 - (1.0 - factor) * height_share * (1.0 - loss / 100.0)
    sheltered_gust = gust * effective_factor
    screen_load = dynamic_pressure_pa(gust) * height * (1.0 - loss / 100.0) / 1_000.0
    state = first_failure_state(
        (not known, "screen_type_unknown_no_shelter_assumed"),
        (screen_load > capacity, "screen_overloads_parapet"),
        (sheltered_gust >= CLOSE_ALL_M_S, "sheltered_gust_still_closes_deck"),
        (sheltered_gust >= RESTRICT_HIGH_SIDED_M_S, "sheltered_gust_restricts_high_sided"),
        (height < BARRIER_SHELTER_HEIGHT_M, "barrier_below_vehicle_side"),
        (loss >= 20.0, "panel_loss_opens_gust_gaps"),
        ok_state="barrier_shelters_traffic",
    )
    return state_result(
        state,
        screen_type=screen_type,
        sheltered_gust_m_s=round(sheltered_gust, 2),
        screen_load_kn_m=round(screen_load, 3),
        panel_loss_pct=loss,
    )
