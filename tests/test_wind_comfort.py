"""Tests for wind comfort and restrictions."""

from spanmark.wind_comfort import pedestrian_comfort, vehicle_restriction_level


def test_vehicle_restriction_level() -> None:
    result = vehicle_restriction_level(mean_wind_speed_ms=10.0, deck_height_m=10.0)
    assert result["gust_speed_ms"] == 15.0
    assert result["state"] == "no_wind_restriction"


def test_pedestrian_comfort() -> None:
    result = pedestrian_comfort(mean_wind_speed_ms=16.0, exceedance_share=0.1)
    assert result["state"] == "pedestrian_wind_uncomfortable"
