"""Tests for shuttle working capacity."""

from spanmark.shuttle_working import shuttle_capacity


def test_shuttle_capacity() -> None:
    result = shuttle_capacity(
        shuttle_length_m=200.0,
        vehicle_speed_kmh=36.0,
        green_seconds=40.0,
    )
    assert result["clearance_seconds"] == 20.0
    assert result["cycle_seconds"] == 120.0
    assert result["capacity_per_direction_per_hour"] == 600.0
