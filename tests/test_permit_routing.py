"""Tests for abnormal-load permit routing."""

import pytest

from spanmark.errors import ValidationError
from spanmark.permit_routing import RouteBridge, assess_route, permit_conditions


def _bridge(code: str, capacity: float, clearance: float) -> RouteBridge:
    return RouteBridge(
        code=code,
        rated_capacity_t=capacity,
        clearance_m=clearance,
        condition_factor=0.9,
    )


def test_assess_route_blocked() -> None:
    bridges = [_bridge("B1", 100.0, 5.0), _bridge("B2", 50.0, 5.0)]
    result = assess_route(bridges, vehicle_weight_t=60.0, vehicle_height_m=4.0)
    assert result["weakest_bridge"] == "B2"
    assert result["weight_failure_codes"] == ["B2"]
    assert result["state"] == "route_blocked_by_capacity"


def test_assess_route_clear() -> None:
    bridges = [_bridge("B1", 100.0, 5.0)]
    result = assess_route(bridges, vehicle_weight_t=60.0, vehicle_height_m=4.0)
    assert result["traversable"] is True
    assert result["capacity_margin_ratio"] == 1.5


def test_permit_conditions() -> None:
    from spanmark.permit_routing import permit_conditions

    bridges = [_bridge("B1", 70.0, 5.0)]
    result = permit_conditions(
        bridges,
        vehicle_weight_t=60.0,
        vehicle_height_m=4.0,
        axle_count=4,
    )
    assert "escort_vehicle_required" in result["conditions"]
    assert result["axle_load_t"] == 15.0
    assert result["state"] == "permit_with_conditions"


def test_route_bridge_validation() -> None:
    with pytest.raises(ValidationError, match="code must not be blank"):
        RouteBridge(code=" ", rated_capacity_t=100.0, clearance_m=5.0, condition_factor=0.9)
    with pytest.raises(ValidationError, match=r"condition factor must be in"):
        RouteBridge(code="B1", rated_capacity_t=100.0, clearance_m=5.0, condition_factor=0.0)


def test_assess_route_branches() -> None:
    empty = assess_route([], vehicle_weight_t=60.0, vehicle_height_m=4.0)
    assert empty == {"state": "route_has_no_bridges", "traversable": True}
    low = assess_route([_bridge("B1", 100.0, 4.5)], vehicle_weight_t=60.0, vehicle_height_m=5.0)
    assert low["state"] == "route_blocked_by_clearance"
    assert low["height_failure_codes"] == ["B1"]
    assert low["tightest_bridge"] == "B1"
    tight = assess_route([_bridge("B1", 65.0, 5.0)], vehicle_weight_t=55.0, vehicle_height_m=4.0)
    assert tight["capacity_margin_ratio"] == 1.0636
    assert tight["state"] == "route_traversable_with_conditions"


def test_permit_conditions_branches() -> None:
    with pytest.raises(ValidationError, match="axle count"):
        permit_conditions(
            [_bridge("B1", 100.0, 5.0)], vehicle_weight_t=60.0, vehicle_height_m=4.0, axle_count=0
        )
    refused = permit_conditions(
        [_bridge("B1", 100.0, 5.0)], vehicle_weight_t=120.0, vehicle_height_m=4.0, axle_count=6
    )
    assert refused["state"] == "permit_refused_route_not_traversable"
    assert refused["conditions"] == []
    marginal = permit_conditions(
        [_bridge("B1", 65.0, 5.0)], vehicle_weight_t=55.0, vehicle_height_m=4.8, axle_count=3
    )
    assert marginal["conditions"] == [
        "escort_vehicle_required",
        "crawl_speed_over_weakest_bridge",
        "pre_crossing_inspection_of_weakest_bridge",
        "height_pole_survey_of_tightest_bridge",
        "axle_load_spreading_required",
    ]
    clear = permit_conditions(
        [_bridge("B1", 100.0, 6.0)], vehicle_weight_t=50.0, vehicle_height_m=4.0, axle_count=5
    )
    assert clear["state"] == "permit_unconditional"
    assert clear["conditions"] == []
