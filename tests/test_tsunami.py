from __future__ import annotations

import pytest

from spanmark import tsunami


def test_bore_speed_and_deck_load_arithmetic() -> None:
    assert tsunami.bore_speed_m_s(water_depth_m=4.0) == pytest.approx(6.264)
    assert tsunami.deck_load_kn_per_m(flow_depth_m=2.0, flow_speed_m_s=6.0) == pytest.approx(73.8)


def test_tsunami_assessment_states() -> None:
    inundated = tsunami.tsunami_assessment(
        wave_height_m=8.0,
        deck_elevation_m=10.0,
        approach_elevation_m=5.0,
        girder_depth_m=2.0,
        lateral_capacity_kn_per_m=200.0,
    )
    assert inundated["state"] == "approach_inundated"
    assert inundated["approach_depth_m"] == pytest.approx(3.0)
    swept = tsunami.tsunami_assessment(
        wave_height_m=12.0,
        deck_elevation_m=10.0,
        approach_elevation_m=5.0,
        girder_depth_m=2.0,
        lateral_capacity_kn_per_m=200.0,
    )
    assert swept["state"] == "deck_swept"
    assert swept["deck_load_kn_per_m"] == pytest.approx(241.33)
    dry = tsunami.tsunami_assessment(
        wave_height_m=3.0,
        deck_elevation_m=10.0,
        approach_elevation_m=5.0,
        girder_depth_m=2.0,
        lateral_capacity_kn_per_m=200.0,
    )
    assert dry["state"] == "crossing_dry"
