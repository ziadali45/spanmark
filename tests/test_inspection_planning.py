"""Inspection campaign planning: crew-day grouping."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.inspection_planning import (
    CrewDay,
    DueBridge,
    campaign_capacity,
    campaign_summary,
    crew_day_balance,
    geographic_spread_profile,
    overdue_priority_profile,
    plan_campaign,
    route_order_saving,
    seasonal_window_fit,
)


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


def test_due_bridge_more_validation() -> None:
    with pytest.raises(ValidationError, match="code must not be blank"):
        _bridge(" ", 51.0, 1.0)
    with pytest.raises(ValidationError, match=r"longitude 181.0 outside"):
        DueBridge(code="A", latitude=51.0, longitude=181.0, priority=1.0, inspection_hours=2.0)
    assert CrewDay().travel_share == 0.0


def _plan(days: list, placed: int, unplaced: int) -> dict:
    return {"days": days, "bridges_placed": placed, "bridges_unplaced": unplaced}


def test_campaign_summary_bands() -> None:
    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 51.1, 1.0)]
    day = {"bridges": ["A"], "travel_hours": 0.5, "inspection_hours": 2.0}
    incomplete = campaign_summary(bridges, _plan([day], 1, 1))
    assert incomplete["state"] == "campaign_incomplete"
    routine_day = {"bridges": ["B"], "travel_hours": 0.5, "inspection_hours": 2.0}
    urgent = campaign_summary(bridges, _plan([routine_day], 1, 0))
    assert urgent["priority_coverage_share"] == 0.0909
    assert urgent["state"] == "urgent_work_unplaced"
    heavy_day = {"bridges": ["A", "B"], "travel_hours": 4.0, "inspection_hours": 6.0}
    heavy = campaign_summary(bridges, _plan([heavy_day], 2, 0))
    assert heavy["travel_share"] == 0.4
    assert heavy["state"] == "campaign_travel_heavy"
    material_day = {"bridges": ["A", "B"], "travel_hours": 2.0, "inspection_hours": 6.0}
    material = campaign_summary(bridges, _plan([material_day], 2, 0))
    assert material["travel_share"] == 0.25
    assert material["state"] == "campaign_travel_material"


def test_campaign_capacity_bands() -> None:
    empty = campaign_capacity([], crews_available=2)
    assert empty["crew_days_needed"] == 0
    assert empty["state"] == "no_inspections_due"
    many = [_bridge(f"B{index}", 51.0, 1.0) for index in range(300)]
    quarter = campaign_capacity(many, crews_available=1)
    assert quarter["calendar_weeks"] == 20.0
    assert quarter["state"] == "campaign_spans_quarter"
    more = [_bridge(f"B{index}", 51.0, 1.0) for index in range(500)]
    half = campaign_capacity(more, crews_available=1)
    assert half["state"] == "campaign_spans_half_year"
    with pytest.raises(ValidationError, match=r"travel_allowance_share must be in"):
        campaign_capacity(many, crews_available=1, travel_allowance_share=1.0)


def test_route_order_saving_bands() -> None:
    short = route_order_saving([_bridge("A", 51.0, 10.0)])
    assert short["saving_share"] == 0.0
    assert short["state"] == "route_too_short_to_compare"
    modest = route_order_saving(
        [_bridge("A", 51.0, 10.0), _bridge("B", 52.0, 9.0), _bridge("C", 51.9, 8.0)]
    )
    assert modest["route_codes"] == ["A", "C", "B"]
    assert 0.0 < modest["saving_share"] < 0.3
    assert modest["state"] == "routing_saves_travel"
    efficient = route_order_saving(
        [_bridge("A", 51.0, 10.0), _bridge("B", 51.1, 9.0), _bridge("C", 51.2, 8.0)]
    )
    assert efficient["saving_share"] == 0.0
    assert efficient["state"] == "priority_order_already_efficient"


def test_overdue_priority_bands() -> None:
    empty = overdue_priority_profile([])
    assert empty["bridges_due"] == 0
    assert empty["state"] == "due_list_empty"
    material = overdue_priority_profile(
        [
            _bridge("A", 51.0, 10.0),
            _bridge("B", 51.1, 2.0),
            _bridge("C", 51.2, 1.0),
            _bridge("D", 51.3, 1.0),
        ]
    )
    assert material["urgent_share"] == 0.25
    assert material["state"] == "due_list_urgent_material"
    routine = overdue_priority_profile([_bridge("A", 51.0, 2.0), _bridge("B", 51.1, 1.0)])
    assert routine["urgent_count"] == 0
    assert routine["state"] == "due_list_routine_led"


def test_crew_day_balance_bands() -> None:
    none = crew_day_balance({"days": []})
    assert none["day_loads_hours"] == []
    assert none["state"] == "plan_has_no_days"
    uneven = crew_day_balance(
        {
            "days": [
                {"travel_hours": 2.0, "inspection_hours": 6.0},
                {"travel_hours": 1.0, "inspection_hours": 5.0},
            ]
        }
    )
    assert uneven["spread_hours"] == 2.0
    assert uneven["state"] == "crew_days_uneven"
    balanced = crew_day_balance(
        {
            "days": [
                {"travel_hours": 2.0, "inspection_hours": 6.0},
                {"travel_hours": 1.5, "inspection_hours": 6.0},
            ]
        }
    )
    assert balanced["spread_hours"] == 0.5
    assert balanced["state"] == "crew_days_balanced"


def test_geographic_spread_bands() -> None:
    empty = geographic_spread_profile([])
    assert empty["bridges_due"] == 0
    assert empty["state"] == "due_list_empty"
    scattered = geographic_spread_profile([_bridge("A", 51.0, 5.0), _bridge("B", 54.0, 5.0)])
    assert scattered["furthest_distance_km"] > 150.0
    assert scattered["state"] == "due_list_regionally_scattered"
    wide = geographic_spread_profile([_bridge("A", 51.0, 5.0), _bridge("B", 52.2, 5.0)])
    assert wide["mean_distance_km"] > 40.0
    assert wide["furthest_distance_km"] < 150.0
    assert wide["state"] == "due_list_widely_spread"


def test_seasonal_window_bands() -> None:
    tight = seasonal_window_fit(campaign_weeks=11.0, window_weeks=12.0, weather_loss_share=0.0)
    assert tight["slack_weeks"] == 1.0
    assert tight["state"] == "campaign_window_tight"
    fits = seasonal_window_fit(campaign_weeks=8.0, window_weeks=12.0, weather_loss_share=0.0)
    assert fits["slack_weeks"] == 4.0
    assert fits["state"] == "campaign_fits_seasonal_window"
    with pytest.raises(ValidationError, match=r"weather_loss_share must be in"):
        seasonal_window_fit(campaign_weeks=8.0, window_weeks=12.0, weather_loss_share=1.0)
