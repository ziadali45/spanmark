from __future__ import annotations

import pytest

from spanmark import routing
from spanmark.errors import ValidationError


def test_tour_untangles_crossed_register_order() -> None:
    # Register order crosses the square twice: legs of
    # 14.142 + 10 + 14.142 + 10 = 48.284 km. The perimeter
    # tour is 40 km, saving 17.16 percent of the driving.
    result = routing.inspection_tour([(0.0, 0.0), (10.0, 10.0), (10.0, 0.0), (0.0, 10.0)])
    assert result["tour_km"] == 40.0
    assert result["register_order_km"] == 48.284
    assert result["saving_share"] == 0.1716
    assert result["visit_order"][0] == 0
    assert sorted(result["visit_order"]) == [0, 1, 2, 3]
    assert result["state"] == "reordering_worth_doing"


def test_tour_register_order_already_optimal() -> None:
    result = routing.inspection_tour([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])
    assert result["tour_km"] == 40.0
    assert result["saving_share"] == 0.0
    assert result["state"] == "register_order_already_optimal"


def test_tour_rejects_depot_alone() -> None:
    with pytest.raises(ValidationError):
        routing.inspection_tour([(0.0, 0.0)])


def test_tour_day_feasibility_overruns() -> None:
    result = routing.tour_day_feasibility(
        bridges_to_visit=6,
        tour_km=120.0,
        inspection_hours_per_bridge=1.0,
        driving_speed_kmh=60.0,
        working_hours=8.0,
        access_setup_hours_per_bridge=0.5,
    )
    assert result["total_hours"] == 11.0
    assert result["state"] == "tour_overruns_day_badly_split_it"
