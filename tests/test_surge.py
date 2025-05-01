from __future__ import annotations

import pytest

from spanmark import surge


def test_surge_height_components() -> None:
    calm = surge.surge_height_m(
        pressure_drop_hpa=50.0, wind_speed_m_s=0.0, fetch_km=100.0, water_depth_m=20.0
    )
    assert calm == pytest.approx(0.5)
    storm = surge.surge_height_m(
        pressure_drop_hpa=50.0, wind_speed_m_s=30.0, fetch_km=100.0, water_depth_m=20.0
    )
    assert storm > calm


def test_deck_inundation_states() -> None:
    clear = surge.deck_inundation_assessment(
        tide_level_m=2.0, surge_m=1.0, wave_height_m=1.0, soffit_m=8.0, approach_road_m=5.0
    )
    assert clear["state"] == "surge_clear"
    flooded = surge.deck_inundation_assessment(
        tide_level_m=3.0, surge_m=2.5, wave_height_m=1.0, soffit_m=9.0, approach_road_m=5.0
    )
    assert flooded["state"] == "approach_impassable"
    assert flooded["approach_depth_m"] == pytest.approx(0.5)
    striking = surge.deck_inundation_assessment(
        tide_level_m=4.0, surge_m=3.0, wave_height_m=3.0, soffit_m=8.5, approach_road_m=5.0
    )
    assert striking["state"] == "wave_strikes_soffit"


def test_wave_uplift_states() -> None:
    adequate = surge.wave_uplift_assessment(
        wave_height_m=1.0,
        deck_width_m=12.0,
        girder_depth_m=2.0,
        deck_weight_kn_m=200.0,
        bearing_hold_down_kn_m=50.0,
    )
    assert adequate["state"] == "uplift_adequate"
    lifting = surge.wave_uplift_assessment(
        wave_height_m=4.0,
        deck_width_m=12.0,
        girder_depth_m=2.0,
        deck_weight_kn_m=120.0,
        bearing_hold_down_kn_m=0.0,
    )
    assert lifting["state"] == "deck_lifts"


def test_evacuation_window_states() -> None:
    adequate = surge.evacuation_assessment(
        tide_level_m=2.0,
        surge_m=1.0,
        wave_height_m=1.0,
        approach_road_m=5.0,
        rise_rate_m_h=0.2,
        evacuation_hours=4.0,
    )
    assert adequate["state"] == "evacuation_window_adequate"
    assert adequate["hours_until_road_floods"] == pytest.approx(10.0)
    closing = surge.evacuation_assessment(
        tide_level_m=3.0,
        surge_m=1.5,
        wave_height_m=1.0,
        approach_road_m=5.0,
        rise_rate_m_h=0.5,
        evacuation_hours=4.0,
    )
    assert closing["state"] == "closes_during_evacuation"
