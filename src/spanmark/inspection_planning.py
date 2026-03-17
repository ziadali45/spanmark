"""Inspection campaign planning: grouping bridges into crew days.

Inspectors lose more time to travel than to inspection when
campaigns are assembled bridge by bridge. This module groups
due bridges into crew days by proximity and priority, so a
campaign plan states which bridges share a day, how much of
that day is travel, and which due bridges could not be
placed inside the available crew capacity. The planner is a
greedy nearest-neighbour walk seeded by the highest-priority
unplaced bridge, because inspection campaigns are replanned
weekly and a transparent heuristic planners can explain beats
an opaque optimum they cannot defend to auditors.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_count, require_positive


@dataclass(frozen=True)
class DueBridge:
    """One bridge due for inspection in the campaign window."""

    code: str
    latitude: float
    longitude: float
    priority: float
    inspection_hours: float

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("bridge code must not be blank")
        if not -90.0 <= self.latitude <= 90.0:
            raise ValidationError(f"latitude {self.latitude} outside [-90, 90]")
        if not -180.0 <= self.longitude <= 180.0:
            raise ValidationError(f"longitude {self.longitude} outside [-180, 180]")
        if self.priority < 0.0:
            raise ValidationError("priority must not be negative")
        if self.inspection_hours <= 0.0:
            raise ValidationError("inspection_hours must be positive")


@dataclass
class CrewDay:
    """One crew's day: an ordered route and its time budget."""

    bridges: list[DueBridge] = field(default_factory=list)
    travel_hours: float = 0.0

    @property
    def inspection_hours(self) -> float:
        return sum(bridge.inspection_hours for bridge in self.bridges)

    @property
    def total_hours(self) -> float:
        return self.travel_hours + self.inspection_hours

    @property
    def travel_share(self) -> float:
        if self.total_hours == 0.0:
            return 0.0
        return self.travel_hours / self.total_hours


def _distance_km(first: DueBridge, second: DueBridge) -> float:
    """Great-circle distance between two bridges, kilometres."""
    lat1 = math.radians(first.latitude)
    lat2 = math.radians(second.latitude)
    delta_lat = lat2 - lat1
    delta_lon = math.radians(second.longitude - first.longitude)
    haversine = (
        math.sin(delta_lat / 2.0) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2.0) ** 2
    )
    return 6371.0 * 2.0 * math.asin(math.sqrt(haversine))


def plan_campaign(
    bridges: list[DueBridge],
    *,
    crew_days_available: int,
    day_hours: float = 8.0,
    average_speed_kmh: float = 50.0,
) -> dict[str, Any]:
    """Group due bridges into crew days within capacity.

    Days are seeded by the highest-priority unplaced bridge
    and filled by nearest neighbour while the day budget
    allows, so urgent bridges anchor routes and nearby
    routine bridges ride along instead of waiting for a
    dedicated trip. Bridges that fit nowhere are reported
    unplaced with their priority, never silently dropped.
    """
    days_available = require_count(crew_days_available, "crew_days_available", max_count=10_000)
    budget = require_positive(day_hours, "day_hours", max_value=24.0)
    speed = require_positive(average_speed_kmh, "average_speed_kmh", max_value=200.0)
    unplaced = sorted(bridges, key=lambda bridge: (-bridge.priority, bridge.code))
    days: list[CrewDay] = []
    while unplaced and len(days) < days_available:
        seed = unplaced.pop(0)
        day = CrewDay(bridges=[seed])
        while unplaced:
            current = day.bridges[-1]
            nearest = min(unplaced, key=lambda bridge: _distance_km(current, bridge))
            leg_hours = _distance_km(current, nearest) / speed
            if day.total_hours + leg_hours + nearest.inspection_hours > budget:
                break
            day.travel_hours += leg_hours
            day.bridges.append(nearest)
            unplaced.remove(nearest)
        days.append(day)
    placed = sum(len(day.bridges) for day in days)
    return {
        "state": "campaign_fully_placed" if not unplaced else "campaign_over_capacity",
        "crew_days_used": len(days),
        "bridges_placed": placed,
        "bridges_unplaced": len(unplaced),
        "unplaced_codes": [bridge.code for bridge in unplaced],
        "days": [
            {
                "bridges": [bridge.code for bridge in day.bridges],
                "travel_hours": round(day.travel_hours, 4),
                "inspection_hours": round(day.inspection_hours, 4),
                "travel_share": round(day.travel_share, 4),
            }
            for day in days
        ],
    }


def campaign_summary(bridges: list[DueBridge], plan: dict[str, Any]) -> dict[str, Any]:
    """Travel efficiency and priority coverage of a plan.

    A plan whose crews spend a third of their hours
    driving is a routing failure, however complete its
    placement, and placing routine bridges while urgent
    ones wait is failure disguised as throughput. The
    summary states both: travel share across the day
    routes, and the priority-weighted share of due work
    actually placed.
    """
    days = plan["days"]
    travel = sum(day["travel_hours"] for day in days)
    inspection = sum(day["inspection_hours"] for day in days)
    share = travel / (travel + inspection) if travel + inspection else 0.0
    placed_codes = {code for day in days for code in day["bridges"]}
    total_priority = sum(bridge.priority for bridge in bridges)
    placed_priority = sum(bridge.priority for bridge in bridges if bridge.code in placed_codes)
    coverage = placed_priority / total_priority if total_priority else 1.0
    if plan["bridges_unplaced"]:
        state = "campaign_incomplete"
    elif coverage < 0.7:
        state = "urgent_work_unplaced"
    elif share >= 0.35:
        state = "campaign_travel_heavy"
    elif share >= 0.2:
        state = "campaign_travel_material"
    else:
        state = "campaign_efficient"
    return {
        "state": state,
        "travel_hours": round(travel, 4),
        "inspection_hours": round(inspection, 4),
        "travel_share": round(share, 4),
        "bridges_per_day": round(plan["bridges_placed"] / len(days), 4) if days else 0.0,
        "priority_coverage_share": round(coverage, 4),
        "placed_priority": round(placed_priority, 4),
        "total_priority": round(total_priority, 4),
    }


def campaign_capacity(
    bridges: list[DueBridge],
    *,
    crews_available: int,
    day_hours: float = 8.0,
    travel_allowance_share: float = 0.25,
    working_days_per_week: int = 5,
) -> dict[str, Any]:
    """Crew days and calendar span for the due list.

    Capacity requests need a defensible arithmetic: total
    inspection hours grossed up by the travel share crews
    historically burn, divided by the working day, then
    spread across parallel crews into calendar weeks, the
    number stakeholders actually plan around. The estimate
    states its allowance so planners can argue with the
    assumption instead of the answer.
    """
    budget = require_positive(day_hours, "day_hours", max_value=24.0)
    if not 0.0 <= travel_allowance_share < 1.0:
        raise ValidationError("travel_allowance_share must be in [0, 1)")
    crews = require_count(crews_available, "crews_available", max_count=10_000)
    per_week = require_count(working_days_per_week, "working_days_per_week", max_count=7)
    inspection = sum(bridge.inspection_hours for bridge in bridges)
    grossed = inspection / (1.0 - travel_allowance_share)
    days_needed = math.ceil(grossed / budget)
    working_days = math.ceil(days_needed / crews) if days_needed else 0
    calendar_weeks = working_days / per_week
    if not bridges:
        state = "no_inspections_due"
    elif calendar_weeks > 26.0:
        state = "campaign_spans_half_year"
    elif calendar_weeks > 13.0:
        state = "campaign_spans_quarter"
    else:
        state = "campaign_within_quarter"
    return {
        "state": state,
        "bridges_due": len(bridges),
        "inspection_hours": round(inspection, 4),
        "grossed_hours": round(grossed, 4),
        "crew_days_needed": days_needed,
        "working_days": working_days,
        "calendar_weeks": round(calendar_weeks, 4),
        "crews_available": crews,
        "travel_allowance_share": travel_allowance_share,
    }


def route_order_saving(
    bridges: list[DueBridge],
    *,
    average_speed_kmh: float = 50.0,
) -> dict[str, Any]:
    """Nearest-neighbour route against priority order travel.

    Visiting in priority order zigzags across the network;
    nearest-neighbour ordering from the most urgent bridge
    usually halves the driving. Comparing both orders on
    the same due list states what routing discipline is
    worth before a campaign is committed.
    """
    speed = require_positive(average_speed_kmh, "average_speed_kmh", max_value=200.0)
    if len(bridges) < 2:
        return {
            "state": "route_too_short_to_compare",
            "priority_order_km": 0.0,
            "nearest_neighbour_km": 0.0,
            "saving_share": 0.0,
        }
    by_priority = sorted(bridges, key=lambda bridge: (-bridge.priority, bridge.code))
    priority_km = sum(_distance_km(first, second) for first, second in pairwise(by_priority))
    remaining = list(by_priority[1:])
    route = [by_priority[0]]
    while remaining:
        nearest = min(remaining, key=lambda bridge: _distance_km(route[-1], bridge))
        route.append(nearest)
        remaining.remove(nearest)
    routed_km = sum(_distance_km(first, second) for first, second in pairwise(route))
    saving = (priority_km - routed_km) / priority_km if priority_km else 0.0
    if saving >= 0.3:
        state = "routing_saves_a_third_of_travel"
    elif saving > 0.0:
        state = "routing_saves_travel"
    else:
        state = "priority_order_already_efficient"
    return {
        "state": state,
        "priority_order_km": round(priority_km, 4),
        "nearest_neighbour_km": round(routed_km, 4),
        "saving_share": round(saving, 4),
        "saving_hours": round((priority_km - routed_km) / speed, 4),
        "route_codes": [bridge.code for bridge in route],
    }


def overdue_priority_profile(
    bridges: list[DueBridge],
    *,
    overdue_threshold: float = 8.0,
) -> dict[str, Any]:
    """Priority distribution of the due list by band.

    Campaigns fail quietly when the due list is mostly
    urgent work wearing routine labels, or when a long
    tail of low-priority bridges consumes the crew days
    that urgent crossings needed. Banding priorities
    into urgent, elevated, and routine shares states
    the shape of the backlog before routing begins,
    and naming the most urgent bridges keeps the
    conversation on named crossings rather than an
    abstract count that nobody owns.
    """
    threshold = require_positive(overdue_threshold, "overdue_threshold", max_value=100.0)
    urgent = [bridge for bridge in bridges if bridge.priority >= threshold]
    elevated = [bridge for bridge in bridges if threshold / 2 <= bridge.priority < threshold]
    routine = [bridge for bridge in bridges if bridge.priority < threshold / 2]
    total = len(bridges)
    urgent_share = len(urgent) / total if total else 0.0
    if not bridges:
        state = "due_list_empty"
    elif urgent_share >= 0.5:
        state = "due_list_mostly_urgent"
    elif urgent_share >= 0.25:
        state = "due_list_urgent_material"
    else:
        state = "due_list_routine_led"
    ranked = sorted(bridges, key=lambda bridge: (-bridge.priority, bridge.code))
    return {
        "state": state,
        "bridges_due": total,
        "urgent_count": len(urgent),
        "elevated_count": len(elevated),
        "routine_count": len(routine),
        "urgent_share": round(urgent_share, 4),
        "most_urgent_codes": [bridge.code for bridge in ranked[:5]],
        "urgent_inspection_hours": round(sum(b.inspection_hours for b in urgent), 4),
    }


def crew_day_balance(plan: dict[str, Any]) -> dict[str, Any]:
    """Load balance across the days of a campaign plan.

    A plan can be efficient on average while one crew
    day runs to exhaustion and another finishes by
    lunch. Spread between the busiest and quietest
    day, and the share of days near the hour limit,
    state whether rebalancing would recover a day or
    whether the shape is honestly uneven because the
    bridges themselves are.
    """
    days = plan["days"]
    loads = [day["travel_hours"] + day["inspection_hours"] for day in days]
    if not loads:
        return {"state": "plan_has_no_days", "day_loads_hours": []}
    busiest = max(loads)
    quietest = min(loads)
    mean_load = sum(loads) / len(loads)
    spread = busiest - quietest
    if spread >= 3.0:
        state = "crew_days_badly_unbalanced"
    elif spread >= 1.5:
        state = "crew_days_uneven"
    else:
        state = "crew_days_balanced"
    return {
        "state": state,
        "day_loads_hours": [round(load, 4) for load in loads],
        "busiest_day_hours": round(busiest, 4),
        "quietest_day_hours": round(quietest, 4),
        "mean_day_hours": round(mean_load, 4),
        "spread_hours": round(spread, 4),
    }


def geographic_spread_profile(bridges: list[DueBridge]) -> dict[str, Any]:
    """Geographic spread of the due list around its centre.

    A due list clustered in one valley routes itself;
    the same count scattered across a region needs
    staging, overnight stops, and honest travel
    allowances. Mean and furthest distance from the
    priority-weighted centre state which campaign this
    actually is before crew days are promised.
    """
    if not bridges:
        return {"state": "due_list_empty", "bridges_due": 0}
    weight = sum(bridge.priority for bridge in bridges) or float(len(bridges))
    centre_lat = sum(bridge.latitude * bridge.priority for bridge in bridges) / weight
    centre_lon = sum(bridge.longitude * bridge.priority for bridge in bridges) / weight
    centre = DueBridge(
        code="CENTRE",
        latitude=centre_lat,
        longitude=centre_lon,
        priority=1.0,
        inspection_hours=1.0,
    )
    distances = [_distance_km(centre, bridge) for bridge in bridges]
    mean_distance = sum(distances) / len(distances)
    furthest = max(distances)
    if furthest >= 150.0:
        state = "due_list_regionally_scattered"
    elif mean_distance >= 40.0:
        state = "due_list_widely_spread"
    else:
        state = "due_list_clustered"
    return {
        "state": state,
        "bridges_due": len(bridges),
        "centre_latitude": round(centre_lat, 4),
        "centre_longitude": round(centre_lon, 4),
        "mean_distance_km": round(mean_distance, 4),
        "furthest_distance_km": round(furthest, 4),
    }


def seasonal_window_fit(
    *,
    campaign_weeks: float,
    window_weeks: float,
    weather_loss_share: float,
) -> dict[str, Any]:
    """Campaign length against the seasonal work window.

    River and upland crossings have seasons when access
    is safe and seasons when it is not. A campaign that
    only fits its window by assuming no weather loss
    will spill into the closed season with crews stood
    down; grossing the campaign by the historical loss
    share states the honest fit.
    """
    campaign = require_positive(campaign_weeks, "campaign_weeks", max_value=520.0)
    window = require_positive(window_weeks, "window_weeks", max_value=52.0)
    if not 0.0 <= weather_loss_share < 1.0:
        raise ValidationError("weather_loss_share must be in [0, 1)")
    grossed = campaign / (1.0 - weather_loss_share)
    if grossed > window:
        state = "campaign_spills_past_seasonal_window"
    elif grossed > window * 0.85:
        state = "campaign_window_tight"
    else:
        state = "campaign_fits_seasonal_window"
    return {
        "state": state,
        "campaign_weeks": campaign,
        "grossed_weeks": round(grossed, 4),
        "window_weeks": window,
        "slack_weeks": round(window - grossed, 4),
    }
