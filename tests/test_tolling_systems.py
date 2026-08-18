"""Tests for tolling systems."""

from spanmark.tolling_systems import toll_plaza_capacity, toll_revenue


def test_toll_revenue() -> None:
    result = toll_revenue(vehicles_per_day=20_000.0, toll_per_vehicle=5.0)
    assert result["gross_daily_revenue"] == 100_000.0
    assert result["net_annual_revenue"] == 31_025_000.0


def test_toll_plaza_capacity() -> None:
    result = toll_plaza_capacity(
        lanes=10,
        service_seconds_per_vehicle=6.0,
        peak_vehicles_per_hour=5000.0,
    )
    assert result["capacity_vehicles_per_hour"] == 6000.0
    assert result["state"] == "plaza_capacity_adequate"
