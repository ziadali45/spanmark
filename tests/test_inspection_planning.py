"""Inspection campaign planning: crew-day grouping."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.inspection_planning import DueBridge, plan_campaign


def _bridge(code: str, lat: float, priority: float) -> DueBridge:
    return DueBridge(
        code=code,
        latitude=lat,
        longitude=0.0,
        priority=priority,
        inspection_hours=2.0,
    )


def test_campaign_groups_nearby_bridges() -> None:
    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 51.1, 1.0), _bridge("C", 52.0, 5.0)]
    result = plan_campaign(bridges, crew_days_available=2)
    assert result["state"] == "campaign_fully_placed"
    assert result["bridges_placed"] == 3
    assert result["days"][0]["bridges"][0] == "A"


def test_campaign_reports_unplaced() -> None:
    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 55.0, 1.0)]
    result = plan_campaign(bridges, crew_days_available=1, day_hours=3.0)
    assert result["state"] == "campaign_over_capacity"
    assert result["unplaced_codes"] == ["B"]


def test_due_bridge_validation() -> None:
    with pytest.raises(ValidationError):
        _bridge("A", 91.0, 1.0)


def test_campaign_summary() -> None:
    from spanmark.inspection_planning import campaign_summary

    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 51.1, 1.0)]
    plan = plan_campaign(bridges, crew_days_available=1)
    result = campaign_summary(bridges, plan)
    assert result["bridges_per_day"] == 2.0
    assert result["priority_coverage_share"] == 1.0
    assert result["state"] == "campaign_efficient"


def test_campaign_capacity() -> None:
    from spanmark.inspection_planning import campaign_capacity

    bridges = [_bridge(chr(65 + index), 51.0, 1.0) for index in range(10)]
    result = campaign_capacity(bridges, crews_available=2)
    assert result["inspection_hours"] == 20.0
    assert result["crew_days_needed"] == 4
    assert result["working_days"] == 2
    assert result["state"] == "campaign_within_quarter"


def test_route_order_saving() -> None:
    from spanmark.inspection_planning import route_order_saving

    bridges = [
        _bridge("A", 51.0, 10.0),
        _bridge("B", 53.0, 9.0),
        _bridge("C", 51.1, 1.0),
    ]
    result = route_order_saving(bridges)
    assert result["route_codes"] == ["A", "C", "B"]
    assert result["saving_share"] > 0.3
    assert result["state"] == "routing_saves_a_third_of_travel"


def test_overdue_priority_profile() -> None:
    from spanmark.inspection_planning import overdue_priority_profile

    bridges = [
        _bridge("A", 51.0, 10.0),
        _bridge("B", 51.1, 9.0),
        _bridge("C", 51.2, 2.0),
        _bridge("D", 51.3, 1.0),
    ]
    result = overdue_priority_profile(bridges)
    assert result["urgent_count"] == 2
    assert result["urgent_share"] == 0.5
    assert result["most_urgent_codes"][:2] == ["A", "B"]
    assert result["state"] == "due_list_mostly_urgent"


def test_crew_day_balance() -> None:
    from spanmark.inspection_planning import crew_day_balance

    plan = {
        "days": [
            {"travel_hours": 2.0, "inspection_hours": 6.0},
            {"travel_hours": 0.5, "inspection_hours": 2.0},
        ]
    }
    result = crew_day_balance(plan)
    assert result["spread_hours"] == 5.5
    assert result["state"] == "crew_days_badly_unbalanced"


def test_geographic_spread_profile() -> None:
    from spanmark.inspection_planning import geographic_spread_profile

    bridges = [_bridge("A", 51.0, 5.0), _bridge("B", 51.1, 5.0)]
    result = geographic_spread_profile(bridges)
    assert result["centre_latitude"] == 51.05
    assert result["state"] == "due_list_clustered"


def test_seasonal_window_fit() -> None:
    from spanmark.inspection_planning import seasonal_window_fit

    result = seasonal_window_fit(
        campaign_weeks=10.0,
        window_weeks=12.0,
        weather_loss_share=0.25,
    )
    assert result["grossed_weeks"] == 13.3333
    assert result["state"] == "campaign_spills_past_seasonal_window"
