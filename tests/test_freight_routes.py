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


def test_restriction_impact_bands() -> None:
    material = restriction_impact(lorries_per_day=100.0, diversion_extra_km=10.0)
    assert material["annual_extra_lorry_km"] == 300_000.0
    assert material["annual_cost"] == 360_000.0
    assert material["state"] == "restriction_cost_material"
    minor = restriction_impact(lorries_per_day=10.0, diversion_extra_km=5.0)
    assert minor["annual_cost"] == 18_000.0
    assert minor["state"] == "restriction_cost_minor"


def test_route_availability_bands() -> None:
    moderate = route_availability(restriction_days_per_year=10.0)
    assert moderate["availability_share"] == 0.9726
    assert moderate["state"] == "route_availability_moderate"
    good = route_availability(restriction_days_per_year=1.0)
    assert good["availability_share"] == 0.9973
    assert good["state"] == "route_availability_good"
