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
