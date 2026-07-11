"""Tests for freight routes."""

from spanmark.freight_routes import restriction_impact, route_availability


def test_restriction_impact() -> None:
    result = restriction_impact(lorries_per_day=500.0, diversion_extra_km=10.0)
    assert result["annual_extra_lorry_km"] == 1_500_000.0
    assert result["annual_cost"] == 1_800_000.0
    assert result["state"] == "restriction_cost_major_strengthen"


def test_route_availability() -> None:
    result = route_availability(restriction_days_per_year=36.5)
    assert result["availability_share"] == 0.9
    assert result["state"] == "route_availability_poor"
