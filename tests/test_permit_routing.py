"""Tests for abnormal-load permit routing."""

from spanmark.permit_routing import RouteBridge, assess_route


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
