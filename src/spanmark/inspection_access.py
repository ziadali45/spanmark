"""Inspection access: choosing how inspectors reach the steel.

The cheapest access that reaches every element wins,
but underbridge units, rope access, scaffolds, and
boats each fail differently: height, water, traffic,
and span length rule methods in or out. Selection
states the feasible methods and the binding reason
each excluded method was excluded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class AccessSite:
    """Physical facts that govern access method choice."""

    deck_height_m: float
    over_water: bool
    water_depth_m: float
    traffic_vehicles_per_day: int
    longest_span_m: float
    ground_access: bool

    def __post_init__(self) -> None:
        if self.deck_height_m <= 0.0:
            raise ValidationError("deck height must be positive")
        if self.water_depth_m < 0.0:
            raise ValidationError("water depth must not be negative")
        if self.traffic_vehicles_per_day < 0:
            raise ValidationError("traffic must not be negative")
        if self.longest_span_m <= 0.0:
            raise ValidationError("longest span must be positive")


_METHODS: dict[str, dict[str, Any]] = {
    "ladder_and_platform": {"max_height_m": 6.0, "daily_cost_cents": 40_000},
    "scaffold": {"max_height_m": 30.0, "daily_cost_cents": 180_000},
    "underbridge_unit": {"max_height_m": 60.0, "daily_cost_cents": 350_000},
    "rope_access": {"max_height_m": 200.0, "daily_cost_cents": 220_000},
    "boat_and_platform": {"max_height_m": 25.0, "daily_cost_cents": 260_000},
}


def feasible_methods(site: AccessSite) -> dict[str, Any]:
    """Access methods that can physically work at this site.

    Exclusions carry reasons because the next engineer
    deserves to know whether rope access was rejected
    for height, traffic, or habit.
    """
    feasible: list[str] = []
    excluded: dict[str, str] = {}
    for name, spec in _METHODS.items():
        if site.deck_height_m > spec["max_height_m"]:
            excluded[name] = "deck above method height limit"
        elif name == "boat_and_platform" and not site.over_water:
            excluded[name] = "no water under bridge"
        elif name == "boat_and_platform" and site.water_depth_m < 1.0:
            excluded[name] = "water too shallow for boat"
        elif name == "scaffold" and site.over_water and not site.ground_access:
            excluded[name] = "no ground to found scaffold"
        elif name == "underbridge_unit" and site.traffic_vehicles_per_day > 40_000:
            excluded[name] = "traffic too heavy for lane occupation"
        elif name == "ladder_and_platform" and not site.ground_access:
            excluded[name] = "no ground access for ladder"
        else:
            feasible.append(name)
    if not feasible:
        state = "no_standard_access_method_feasible"
    elif len(feasible) == 1:
        state = "single_access_method_feasible"
    else:
        state = "access_methods_available"
    cheapest = min(feasible, key=lambda name: _METHODS[name]["daily_cost_cents"], default=None)
    return {
        "state": state,
        "feasible_methods": feasible,
        "excluded": excluded,
        "cheapest_method": cheapest,
        "cheapest_daily_cost_cents": _METHODS[cheapest]["daily_cost_cents"] if cheapest else None,
    }
