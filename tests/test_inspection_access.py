"""Tests for inspection access method selection."""

from spanmark.inspection_access import AccessSite, feasible_methods


def test_feasible_methods_river_bridge() -> None:
    site = AccessSite(
        deck_height_m=18.0,
        over_water=True,
        water_depth_m=4.0,
        traffic_vehicles_per_day=8_000,
        longest_span_m=60.0,
        ground_access=False,
    )
    result = feasible_methods(site)
    assert "boat_and_platform" in result["feasible_methods"]
    assert "scaffold" in result["excluded"]
    assert result["cheapest_method"] == "rope_access"


def test_feasible_methods_low_land_bridge() -> None:
    site = AccessSite(
        deck_height_m=4.0,
        over_water=False,
        water_depth_m=0.0,
        traffic_vehicles_per_day=500,
        longest_span_m=12.0,
        ground_access=True,
    )
    result = feasible_methods(site)
    assert result["cheapest_method"] == "ladder_and_platform"
    assert result["state"] == "access_methods_available"


def test_access_campaign_cost() -> None:
    from spanmark.inspection_access import access_campaign_cost

    site = AccessSite(
        deck_height_m=4.0,
        over_water=False,
        water_depth_m=0.0,
        traffic_vehicles_per_day=500,
        longest_span_m=12.0,
        ground_access=True,
    )
    result = access_campaign_cost(
        site,
        elements_to_inspect=40,
        elements_per_day=10.0,
        mobilisation_cents=20_000,
    )
    assert result["days_required"] == 4.0
    assert result["total_cents"] == 180_000
    assert result["state"] == "access_campaign_costed"
