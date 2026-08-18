"""Tests for underwater inspection dive planning."""

import pytest

from spanmark.errors import ValidationError
from spanmark.underwater_inspection import dive_plan, inspection_interval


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
    result = inspection_interval(
        scour_history_events=2,
        foundation_type="spread_footing",
        channel_migration_m_per_year=0.2,
        years_since_last_inspection=4.0,
    )
    assert result["recommended_interval_years"] == 1.5
    assert result["overdue_by_years"] == 2.5
    assert result["state"] == "underwater_inspection_overdue_with_scour_history"


def test_dive_plan_extended_and_error() -> None:
    extended = dive_plan(
        piers_in_water=20, pier_perimeter_m=20.0, water_depth_m=7.0, visibility_m=3.0
    )
    assert extended["inspection_metres"] == 1200.0
    assert extended["diver_hours"] == 100.0
    assert extended["team_days"] == 16.6667
    assert extended["state"] == "dive_campaign_extended"
    with pytest.raises(ValidationError, match="at least one"):
        dive_plan(piers_in_water=0, pier_perimeter_m=20.0, water_depth_m=7.0, visibility_m=3.0)


def test_inspection_interval_bands() -> None:
    adjusted = inspection_interval(
        scour_history_events=1,
        foundation_type="piled",
        channel_migration_m_per_year=1.5,
        years_since_last_inspection=1.0,
    )
    assert adjusted["recommended_interval_years"] == 2.25
    assert adjusted["overdue_by_years"] == 0.0
    assert adjusted["state"] == "underwater_inspection_current"
    overdue = inspection_interval(
        scour_history_events=0,
        foundation_type="rock_socketed",
        channel_migration_m_per_year=0.0,
        years_since_last_inspection=12.0,
    )
    assert overdue["recommended_interval_years"] == 10.0
    assert overdue["overdue_by_years"] == 2.0
    assert overdue["state"] == "underwater_inspection_overdue"


def test_inspection_interval_errors() -> None:
    base = {
        "scour_history_events": 0,
        "foundation_type": "piled",
        "channel_migration_m_per_year": 0.0,
        "years_since_last_inspection": 1.0,
    }
    with pytest.raises(ValidationError, match="scour history"):
        inspection_interval(**{**base, "scour_history_events": -1})
    with pytest.raises(ValidationError, match="channel migration"):
        inspection_interval(**{**base, "channel_migration_m_per_year": -0.1})
    with pytest.raises(ValidationError, match="years since inspection"):
        inspection_interval(**{**base, "years_since_last_inspection": -1.0})
    with pytest.raises(ValidationError, match="unknown foundation type"):
        inspection_interval(**{**base, "foundation_type": "caisson"})
