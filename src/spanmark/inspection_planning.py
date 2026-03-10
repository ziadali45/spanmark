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


def campaign_efficiency(plan: dict[str, Any]) -> dict[str, Any]:
    """Travel efficiency of a finished campaign plan.

    A plan whose crews spend a third of their hours
    driving is a routing failure, however complete its
    placement. Aggregating the day routes states whether
    regrouping or more crew days would help more.
    """
    days = plan["days"]
    travel = sum(day["travel_hours"] for day in days)
    inspection = sum(day["inspection_hours"] for day in days)
    total = travel + inspection
    share = travel / total if total else 0.0
    if plan["bridges_unplaced"]:
        state = "campaign_incomplete"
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
    }


def priority_weighted_coverage(
    bridges: list[DueBridge],
    plan: dict[str, Any],
) -> dict[str, Any]:
    """Priority-weighted share of due work placed.

    Placing many routine bridges while urgent ones wait
    is failure disguised as throughput. Weighting placed
    bridges by priority states whether the campaign
    actually covers the risk it was assembled for.
    """
    placed_codes = {code for day in plan["days"] for code in day["bridges"]}
    total_priority = sum(bridge.priority for bridge in bridges)
    placed_priority = sum(bridge.priority for bridge in bridges if bridge.code in placed_codes)
    coverage = placed_priority / total_priority if total_priority else 1.0
    if coverage < 0.7:
        state = "urgent_work_unplaced"
    elif coverage < 0.9:
        state = "priority_coverage_partial"
    else:
        state = "priority_coverage_strong"
    return {
        "state": state,
        "priority_coverage_share": round(coverage, 4),
        "placed_priority": round(placed_priority, 4),
        "total_priority": round(total_priority, 4),
    }
