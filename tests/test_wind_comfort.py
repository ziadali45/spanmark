"""Tests for wind comfort and restrictions."""

import pytest

from spanmark.errors import ValidationError
from spanmark.wind_comfort import pedestrian_comfort, vehicle_restriction_level


def test_vehicle_restriction_level() -> None:
    result = vehicle_restriction_level(mean_wind_speed_ms=10.0, deck_height_m=10.0)
    assert result["gust_speed_ms"] == 15.0
    assert result["state"] == "no_wind_restriction"


def test_pedestrian_comfort() -> None:
    result = pedestrian_comfort(mean_wind_speed_ms=16.0, exceedance_share=0.1)
    assert result["state"] == "pedestrian_wind_uncomfortable"


def test_vehicle_restriction_bands() -> None:
    closed = vehicle_restriction_level(mean_wind_speed_ms=24.0, deck_height_m=10.0)
    assert closed["gust_speed_ms"] == 36.0
    assert closed["exposure_factor"] == 1.0
    assert closed["state"] == "close_to_all_traffic"
    high_sided = vehicle_restriction_level(mean_wind_speed_ms=20.0, deck_height_m=10.0)
    assert high_sided["gust_speed_ms"] == 30.0
    assert high_sided["state"] == "close_to_high_sided_vehicles"
    advised = vehicle_restriction_level(mean_wind_speed_ms=15.0, deck_height_m=10.0)
    assert advised["gust_speed_ms"] == 22.5
    assert advised["state"] == "speed_restriction_advised"


def test_pedestrian_comfort_bands() -> None:
    brisk = pedestrian_comfort(mean_wind_speed_ms=12.0, exceedance_share=0.1)
    assert brisk["state"] == "pedestrian_wind_brisk"
    comfortable = pedestrian_comfort(mean_wind_speed_ms=5.0, exceedance_share=0.1)
    assert comfortable["state"] == "pedestrian_wind_comfortable"
    with pytest.raises(ValidationError, match=r"exceedance share must be in"):
        pedestrian_comfort(mean_wind_speed_ms=5.0, exceedance_share=1.5)
