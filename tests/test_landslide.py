from __future__ import annotations

import pytest

from spanmark import landslide


def test_impact_pressure_arithmetic() -> None:
    assert landslide.impact_pressure_kpa(flow_speed_m_s=10.0) == pytest.approx(90.0)
    assert landslide.impact_pressure_kpa(flow_speed_m_s=0.0) == pytest.approx(0.0)


def test_landslide_assessment_states() -> None:
    overturned = landslide.landslide_assessment(
        source_volume_m3=5_000.0,
        vertical_drop_m=200.0,
        distance_to_road_m=600.0,
        flow_speed_m_s=8.0,
        road_width_m=12.0,
    )
    assert overturned["state"] == "parapet_overturned"
    assert overturned["runout_m"] == pytest.approx(700.0)
    assert overturned["impact_pressure_kpa"] == pytest.approx(57.6)
    blocked = landslide.landslide_assessment(
        source_volume_m3=5_000.0,
        vertical_drop_m=200.0,
        distance_to_road_m=600.0,
        flow_speed_m_s=3.0,
        road_width_m=12.0,
    )
    assert blocked["state"] == "road_blocked_deep"
    assert blocked["deposit_depth_m"] == pytest.approx(4.17)
    clear = landslide.landslide_assessment(
        source_volume_m3=5_000.0,
        vertical_drop_m=100.0,
        distance_to_road_m=600.0,
        flow_speed_m_s=5.0,
        road_width_m=12.0,
    )
    assert clear["state"] == "slope_clear_of_road"
    assert clear["runout_margin_m"] == pytest.approx(250.0)


def test_rainfall_trigger_crossed() -> None:
    result = landslide.rainfall_trigger_assessment(
        rain_24h_mm=30.0,
        rain_72h_mm=40.0,
        antecedent_wetness="saturated",
        forecast_rain_mm=10.0,
        slope_angle_deg=35.0,
        road_below_share=0.8,
    )
    assert result["trigger_24h_mm"] == 25.0
    assert result["day_ratio"] == 1.6
    assert result["state"] == "trigger_crossed_close_approach"


def test_rainfall_below_trigger() -> None:
    result = landslide.rainfall_trigger_assessment(
        rain_24h_mm=10.0,
        rain_72h_mm=20.0,
        antecedent_wetness="dry",
        forecast_rain_mm=5.0,
        slope_angle_deg=20.0,
        road_below_share=0.8,
    )
    assert result["state"] == "rainfall_below_trigger"
