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
