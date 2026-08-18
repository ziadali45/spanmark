"""Tests for business continuity."""

from spanmark.business_continuity import alternative_capacity, recovery_timeline


def test_alternative_capacity() -> None:
    result = alternative_capacity(
        normal_demand_vehicles_per_day=50_000.0,
        alternative_capacity_vehicles_per_day=30_000.0,
        ferry_capacity_vehicles_per_day=5_000.0,
    )
    assert result["coverage_share"] == 0.7
    assert result["unmet_vehicles_per_day"] == 15_000.0


def test_recovery_timeline() -> None:
    result = recovery_timeline(damage_severity="major", temporary_crossing_weeks=12.0)
    assert result["permanent_repair_weeks"] == 104.0
    assert result["total_disruption_years"] == 2.0
