"""Storm surge against coastal bridge decks and approaches.

Wind stress and low pressure pile sea water against the
coast; surge arriving on a high tide lifts waves into
deck girders designed for air, and floods approach roads
long before the structure itself is threatened. Screening
states surge height from pressure drop and wind setup,
wave crest against soffit, and approach inundation depth.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Inverse barometer response: sea level rise per hectopascal
# of pressure drop, metres.
INVERSE_BAROMETER_M_PER_HPA = 0.01
# Wind setup coefficient for a shallow shelf sea, screening
# value folding drag, density, and fetch geometry.
WIND_SETUP_COEFFICIENT = 3.2e-6


def surge_height_m(
    *,
    pressure_drop_hpa: float,
    wind_speed_m_s: float,
    fetch_km: float,
    water_depth_m: float,
) -> float:
    """Still-water surge from pressure and wind setup.

    Wind setup grows with speed squared and fetch, and
    shrinks as the shelf deepens; the pressure term is the
    sea rising into the low whether wind blows or not.
    """
    drop = require_finite_range(pressure_drop_hpa, "pressure_drop_hpa", 0.0, 150.0)
    wind = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 80.0)
    fetch = require_positive(fetch_km, "fetch_km", max_value=2_000.0)
    depth = require_positive(water_depth_m, "water_depth_m", max_value=500.0)
    setup = WIND_SETUP_COEFFICIENT * wind**2 * fetch * 1000.0 / (GRAVITY_M_S2 * depth)
    return round(drop * INVERSE_BAROMETER_M_PER_HPA + setup, 3)


def _levels(tide_level_m: float, surge_m: float, wave_height_m: float) -> tuple[float, float]:
    tide = require_finite_range(tide_level_m, "tide_level_m", -10.0, 30.0)
    surge = require_finite_range(surge_m, "surge_m", 0.0, 20.0)
    wave = require_finite_range(wave_height_m, "wave_height_m", 0.0, 30.0)
    still_water = tide + surge
    return still_water, still_water + wave * 0.7


def deck_inundation_assessment(
    *,
    tide_level_m: float,
    surge_m: float,
    wave_height_m: float,
    soffit_m: float,
    approach_road_m: float,
) -> dict[str, Any]:
    """Screen surge plus tide and waves against deck and road.

    The road floods first and strands the bridge; wave
    crest reaching the soffit is the structural case,
    because uplift on girders arrives with the water.
    """
    still_water, crest = _levels(tide_level_m, surge_m, wave_height_m)
    soffit = require_finite_range(soffit_m, "soffit_m", -10.0, 200.0)
    road = require_finite_range(approach_road_m, "approach_road_m", -10.0, 200.0)
    state = first_failure_state(
        (crest >= soffit, "wave_strikes_soffit"),
        (still_water >= soffit, "deck_inundated"),
        (still_water > road + 0.3, "approach_impassable"),
        (still_water > road, "approach_flooded"),
        ok_state="surge_clear",
    )
    return state_result(
        state,
        still_water_m=round(still_water, 3),
        wave_crest_m=round(crest, 3),
        soffit_clearance_m=round(soffit - crest, 3),
        approach_depth_m=round(max(still_water - road, 0.0), 3),
    )


def wave_uplift_assessment(
    *,
    wave_height_m: float,
    deck_width_m: float,
    girder_depth_m: float,
    deck_weight_kn_m: float,
    bearing_hold_down_kn_m: float,
) -> dict[str, Any]:
    """Screen wave uplift on a deck the surge has reached.

    Water trapped under the deck between girders lifts
    with each crest; dead weight and bearing hold-down
    are the only answers, and both are per metre of span
    whether the wave is or not.
    """
    wave = require_finite_range(wave_height_m, "wave_height_m", 0.0, 30.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
    girder = require_positive(girder_depth_m, "girder_depth_m", max_value=20.0)
    weight = require_positive(deck_weight_kn_m, "deck_weight_kn_m", max_value=10_000.0)
    hold_down = require_finite_range(
        bearing_hold_down_kn_m, "bearing_hold_down_kn_m", 0.0, 10_000.0
    )
    # Uplift pressure from the crest head over the trapped
    # air pocket, stated as a share of full hydrostatic.
    uplift_kn_m = 0.6 * GRAVITY_M_S2 * wave * width
    trapped_air_m = min(wave, girder)
    resistance = weight + hold_down
    utilisation = uplift_kn_m / resistance
    state = first_failure_state(
        (utilisation > 1.0, "deck_lifts"),
        (utilisation > 0.8, "uplift_margin_low"),
        (trapped_air_m >= girder, "girders_submerged"),
        ok_state="uplift_adequate",
    )
    return state_result(
        state,
        uplift_kn_m=round(uplift_kn_m, 2),
        resistance_kn_m=round(resistance, 2),
        utilisation=round(utilisation, 4),
        trapped_air_depth_m=round(trapped_air_m, 3),
    )


def evacuation_assessment(
    *,
    tide_level_m: float,
    surge_m: float,
    wave_height_m: float,
    approach_road_m: float,
    rise_rate_m_h: float,
    evacuation_hours: float,
) -> dict[str, Any]:
    """Screen whether the approach stays open long enough to clear.

    Closure is a race between rising water and the hours
    evacuation needs; the road depth at the end of that
    window, not at landfall, decides whether the order
    was given in time.
    """
    still_water, _crest = _levels(tide_level_m, surge_m, wave_height_m)
    road = require_finite_range(approach_road_m, "approach_road_m", -10.0, 200.0)
    rise = require_finite_range(rise_rate_m_h, "rise_rate_m_h", 0.0, 10.0)
    hours = require_positive(evacuation_hours, "evacuation_hours", max_value=240.0)
    final_level = still_water + rise * hours
    hours_to_road = (road - still_water) / rise if rise > 0 and still_water < road else None
    state = first_failure_state(
        (still_water > road + 0.3, "already_impassable"),
        (final_level > road + 0.3, "closes_during_evacuation"),
        (final_level > road, "floods_during_evacuation"),
        ok_state="evacuation_window_adequate",
    )
    return state_result(
        state,
        still_water_m=round(still_water, 3),
        final_level_m=round(final_level, 3),
        hours_until_road_floods=round(hours_to_road, 2) if hours_to_road is not None else None,
    )
