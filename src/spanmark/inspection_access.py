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
from spanmark.validation import require_positive_fields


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


def access_campaign_cost(
    site: AccessSite,
    *,
    elements_to_inspect: int,
    elements_per_day: float,
    mobilisation_cents: int,
) -> dict[str, Any]:
    """Cost of inspecting a bridge with the cheapest access.

    Access dominates inspection budgets on tall or wet
    crossings; stating mobilisation beside day rate and
    duration keeps a cheap day rate with ruinous setup
    from winning on paper and losing on site.
    """
    if elements_to_inspect < 1:
        raise ValidationError("elements to inspect must be at least one")
    require_positive_fields(elements_per_day=elements_per_day)
    if mobilisation_cents < 0:
        raise ValidationError("mobilisation must not be negative")
    feasibility = feasible_methods(site)
    if feasibility["cheapest_method"] is None:
        return {
            "state": "access_campaign_impossible",
            "feasibility": feasibility,
        }
    days = elements_to_inspect / elements_per_day
    day_cost = feasibility["cheapest_daily_cost_cents"]
    total = mobilisation_cents + round(days * day_cost)
    access_share = total / max(total, 1)
    if days > 20.0:
        state = "access_campaign_long_duration"
    elif mobilisation_cents > days * day_cost:
        state = "mobilisation_dominates_access_cost"
    else:
        state = "access_campaign_costed"
    return {
        "state": state,
        "method": feasibility["cheapest_method"],
        "days_required": round(days, 4),
        "mobilisation_cents": mobilisation_cents,
        "day_rate_cents": day_cost,
        "total_cents": total,
        "cost_per_element_cents": round(total / elements_to_inspect),
        "access_share_of_total": round(access_share, 4),
    }
