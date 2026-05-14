"""Tests for inspection route planning."""

from spanmark.inspection_route import RouteStop, plan_route


def test_plan_route() -> None:
    result = plan_route(
        depot=RouteStop(code="depot", x_km=0.0, y_km=0.0),
        stops=[
            RouteStop(code="far", x_km=10.0, y_km=0.0),
            RouteStop(code="near", x_km=3.0, y_km=0.0),
            RouteStop(code="mid", x_km=6.0, y_km=0.0),
        ],
    )
    assert result["visit_order"] == ["near", "mid", "far"]
    assert result["tour_length_km"] == 10.0
