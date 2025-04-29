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
GRAVITY = 9.81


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
    setup = WIND_SETUP_COEFFICIENT * wind**2 * fetch * 1000.0 / (GRAVITY * depth)
    return round(drop * INVERSE_BAROMETER_M_PER_HPA + setup, 3)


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
    tide = require_finite_range(tide_level_m, "tide_level_m", -10.0, 30.0)
    surge = require_finite_range(surge_m, "surge_m", 0.0, 20.0)
    wave = require_finite_range(wave_height_m, "wave_height_m", 0.0, 30.0)
    soffit = require_finite_range(soffit_m, "soffit_m", -10.0, 200.0)
    road = require_finite_range(approach_road_m, "approach_road_m", -10.0, 200.0)
    still_water = tide + surge
    crest = still_water + wave * 0.7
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
