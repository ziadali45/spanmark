"""Tests for port interface."""

from spanmark.port_interface import crane_wheel_load, turning_swept_path


def test_crane_wheel_load() -> None:
    result = crane_wheel_load(
        crane_weight_t=100.0,
        container_weight_t=40.0,
        wheel_count=8,
    )
    assert result["wheel_load_t"] == 21.875
    assert result["state"] == "wheel_load_ordinary"


def test_turning_swept_path() -> None:
    result = turning_swept_path(
        vehicle_length_m=16.0,
        wheelbase_m=10.0,
        turn_radius_m=15.0,
    )
    assert result["swept_width_m"] > 2.55
