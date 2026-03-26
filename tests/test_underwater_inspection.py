"""Tests for underwater inspection dive planning."""

from spanmark.underwater_inspection import dive_plan


def test_dive_plan() -> None:
    result = dive_plan(
        piers_in_water=4,
        pier_perimeter_m=20.0,
        water_depth_m=7.0,
        visibility_m=3.0,
    )
    assert result["depth_bands_per_pier"] == 3
    assert result["inspection_metres"] == 240.0
    assert result["diver_hours"] == 20.0
    assert result["state"] == "dive_plan_feasible"


def test_dive_plan_poor_visibility() -> None:
    result = dive_plan(
        piers_in_water=2,
        pier_perimeter_m=20.0,
        water_depth_m=4.0,
        visibility_m=0.3,
    )
    assert result["sonar_recommended"] is True
    assert result["state"] == "visibility_too_poor_for_visual_inspection"
