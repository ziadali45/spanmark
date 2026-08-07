"""Tests for inspection access method selection."""

import pytest

from spanmark.errors import ValidationError
from spanmark.inspection_access import AccessSite, access_campaign_cost, feasible_methods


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


def _site(**overrides) -> AccessSite:
    base = {
        "deck_height_m": 10.0,
        "over_water": False,
        "water_depth_m": 0.0,
        "traffic_vehicles_per_day": 500,
        "longest_span_m": 30.0,
        "ground_access": True,
    }
    return AccessSite(**{**base, **overrides})


def test_feasible_methods_exclusions() -> None:
    shallow = feasible_methods(_site(over_water=True, water_depth_m=0.5))
    assert shallow["excluded"]["boat_and_platform"] == "water too shallow for boat"
    busy = feasible_methods(_site(traffic_vehicles_per_day=50_000))
    assert busy["excluded"]["underbridge_unit"] == "traffic too heavy for lane occupation"
    no_ground = feasible_methods(_site(deck_height_m=4.0, ground_access=False))
    assert no_ground["excluded"]["ladder_and_platform"] == "no ground access for ladder"


def test_feasible_methods_none_and_single() -> None:
    none = feasible_methods(_site(deck_height_m=250.0))
    assert none["feasible_methods"] == []
    assert none["cheapest_method"] is None
    assert none["cheapest_daily_cost_cents"] is None
    assert none["state"] == "no_standard_access_method_feasible"
    single = feasible_methods(_site(deck_height_m=100.0))
    assert single["feasible_methods"] == ["rope_access"]
    assert single["cheapest_daily_cost_cents"] == 220_000
    assert single["state"] == "single_access_method_feasible"


def test_access_campaign_bands() -> None:
    impossible = access_campaign_cost(
        _site(deck_height_m=250.0),
        elements_to_inspect=40,
        elements_per_day=10.0,
        mobilisation_cents=20_000,
    )
    assert impossible["state"] == "access_campaign_impossible"
    low = _site(deck_height_m=4.0)
    long_campaign = access_campaign_cost(
        low, elements_to_inspect=400, elements_per_day=10.0, mobilisation_cents=20_000
    )
    assert long_campaign["days_required"] == 40.0
    assert long_campaign["total_cents"] == 1_620_000
    assert long_campaign["state"] == "access_campaign_long_duration"
    dominated = access_campaign_cost(
        low, elements_to_inspect=10, elements_per_day=10.0, mobilisation_cents=100_000
    )
    assert dominated["total_cents"] == 140_000
    assert dominated["state"] == "mobilisation_dominates_access_cost"
    with pytest.raises(ValidationError, match="at least one"):
        access_campaign_cost(
            low, elements_to_inspect=0, elements_per_day=10.0, mobilisation_cents=0
        )
    with pytest.raises(ValidationError, match="mobilisation must not be negative"):
        access_campaign_cost(
            low, elements_to_inspect=10, elements_per_day=10.0, mobilisation_cents=-1
        )
