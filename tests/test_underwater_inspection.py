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


def test_inspection_interval() -> None:
    from spanmark.underwater_inspection import inspection_interval

    result = inspection_interval(
        scour_history_events=2,
        foundation_type="spread_footing",
        channel_migration_m_per_year=0.2,
        years_since_last_inspection=4.0,
    )
    assert result["recommended_interval_years"] == 1.5
    assert result["overdue_by_years"] == 2.5
    assert result["state"] == "underwater_inspection_overdue_with_scour_history"
