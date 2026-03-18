"""Abnormal-load permit routing across bridge stock.

An overweight vehicle does not care about average
capacity; it cares about the weakest bridge on its
route and the tightest clearance. Permit routing
checks a proposed route bridge by bridge, states the
binding constraint, and prices the escort and
inspection conditions the permit should carry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class RouteBridge:
    """One bridge on a proposed abnormal-load route."""

    code: str
    rated_capacity_t: float
    clearance_m: float
    condition_factor: float

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("bridge code must not be blank")
        if self.rated_capacity_t <= 0.0:
            raise ValidationError("rated capacity must be positive")
        if self.clearance_m <= 0.0:
            raise ValidationError("clearance must be positive")
        if not 0.0 < self.condition_factor <= 1.0:
            raise ValidationError("condition factor must be in (0, 1]")

    @property
    def effective_capacity_t(self) -> float:
        """Rated capacity discounted by current condition."""
        return round(self.rated_capacity_t * self.condition_factor, 4)


def assess_route(
    bridges: list[RouteBridge],
    *,
    vehicle_weight_t: float,
    vehicle_height_m: float,
) -> dict[str, Any]:
    """Whether a vehicle can traverse a route, and where not.

    The binding bridge is named, not averaged away:
    a permit refused for one weak crossing can be
    rerouted around that crossing, while a route-wide
    average tells the haulier nothing actionable.
    """
    if vehicle_weight_t <= 0.0:
        raise ValidationError("vehicle weight must be positive")
    if vehicle_height_m <= 0.0:
        raise ValidationError("vehicle height must be positive")
    if not bridges:
        return {"state": "route_has_no_bridges", "traversable": True}
    weight_failures = [b.code for b in bridges if b.effective_capacity_t < vehicle_weight_t]
    height_failures = [b.code for b in bridges if b.clearance_m < vehicle_height_m]
    weakest = min(bridges, key=lambda bridge: bridge.effective_capacity_t)
    tightest = min(bridges, key=lambda bridge: bridge.clearance_m)
    margin = weakest.effective_capacity_t / vehicle_weight_t
    if weight_failures:
        state = "route_blocked_by_capacity"
    elif height_failures:
        state = "route_blocked_by_clearance"
    elif margin < 1.1:
        state = "route_traversable_with_conditions"
    else:
        state = "route_traversable"
    return {
        "state": state,
        "traversable": not weight_failures and not height_failures,
        "weakest_bridge": weakest.code,
        "weakest_capacity_t": weakest.effective_capacity_t,
        "capacity_margin_ratio": round(margin, 4),
        "tightest_bridge": tightest.code,
        "tightest_clearance_m": tightest.clearance_m,
        "weight_failure_codes": weight_failures,
        "height_failure_codes": height_failures,
    }


def permit_conditions(
    bridges: list[RouteBridge],
    *,
    vehicle_weight_t: float,
    vehicle_height_m: float,
    axle_count: int,
) -> dict[str, Any]:
    """Conditions a permit should carry for a traversable route.

    Escort, speed restriction, and pre-crossing
    inspection are not bureaucracy; they are how a
    marginal crossing is made safe. Conditions scale
    with how close the vehicle runs to the weakest
    bridge's effective capacity.
    """
    if axle_count < 1:
        raise ValidationError("axle count must be at least one")
    assessment = assess_route(
        bridges,
        vehicle_weight_t=vehicle_weight_t,
        vehicle_height_m=vehicle_height_m,
    )
    if not assessment["traversable"]:
        return {
            "state": "permit_refused_route_not_traversable",
            "conditions": [],
            "assessment": assessment,
        }
    margin = assessment["capacity_margin_ratio"]
    conditions: list[str] = []
    if margin < 1.25:
        conditions.append("escort_vehicle_required")
    if margin < 1.1:
        conditions.append("crawl_speed_over_weakest_bridge")
        conditions.append("pre_crossing_inspection_of_weakest_bridge")
    if vehicle_height_m > assessment["tightest_clearance_m"] - 0.3:
        conditions.append("height_pole_survey_of_tightest_bridge")
    axle_load = vehicle_weight_t / axle_count
    if axle_load > 15.0:
        conditions.append("axle_load_spreading_required")
    state = "permit_with_conditions" if conditions else "permit_unconditional"
    return {
        "state": state,
        "conditions": conditions,
        "axle_load_t": round(axle_load, 4),
        "assessment": assessment,
    }
