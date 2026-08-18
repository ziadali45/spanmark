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


def test_crane_wheel_load_bands() -> None:
    heavy = crane_wheel_load(crane_weight_t=200.0, container_weight_t=40.0, wheel_count=6)
    assert heavy["wheel_load_t"] == 50.0
    assert heavy["wheel_load_kn"] == 490.5
    assert heavy["state"] == "wheel_load_heavy_strengthen_deck"
    material = crane_wheel_load(crane_weight_t=200.0, container_weight_t=40.0, wheel_count=10)
    assert material["wheel_load_t"] == 30.0
    assert material["state"] == "wheel_load_material"


def test_turning_swept_path_bands() -> None:
    wide = turning_swept_path(vehicle_length_m=16.0, wheelbase_m=10.0, turn_radius_m=15.0)
    assert wide["swept_width_m"] > 5.0
    assert wide["state"] == "swept_path_wide_widen_approach"
    material = turning_swept_path(vehicle_length_m=16.0, wheelbase_m=8.0, turn_radius_m=15.0)
    assert 4.0 < material["swept_width_m"] < 5.0
    assert material["state"] == "swept_path_material"
    ordinary = turning_swept_path(vehicle_length_m=12.0, wheelbase_m=5.0, turn_radius_m=20.0)
    assert ordinary["swept_width_m"] < 4.0
    assert ordinary["state"] == "swept_path_ordinary"
