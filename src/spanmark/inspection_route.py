"""Inspection routes: visiting bridges in a good order.

Crews tour scattered structures; route order sets
driving hours against inspection hours. Nearest
neighbour with two-opt improvement states a route
close to optimal without exhaustive search.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class RouteStop:
    """A bridge to visit at planar coordinates in km."""

    code: str
    x_km: float
    y_km: float

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("stop code must not be blank")


def _distance(first: RouteStop, second: RouteStop) -> float:
    return math.hypot(first.x_km - second.x_km, first.y_km - second.y_km)


def _tour_length(route: list[RouteStop]) -> float:
    return sum(_distance(route[index], route[index + 1]) for index in range(len(route) - 1))


def plan_route(*, stops: list[RouteStop], depot: RouteStop) -> dict[str, Any]:
    """Nearest-neighbour tour from depot improved by two-opt.

    Greedy picks strand crews at the far end; two-opt
    reversals untangle crossings until no reversal
    shortens the tour.
    """
    if not stops:
        raise ValidationError("at least one stop is required")
    unvisited = list(stops)
    route = [depot]
    while unvisited:
        nearest = min(unvisited, key=lambda stop: _distance(route[-1], stop))
        route.append(nearest)
        unvisited.remove(nearest)
    improved = True
    while improved:
        improved = False
        for first in range(1, len(route) - 1):
            for second in range(first + 1, len(route)):
                candidate = route[:first] + route[first : second + 1][::-1] + route[second + 1 :]
                if _tour_length(candidate) < _tour_length(route) - 1e-9:
                    route = candidate
                    improved = True
    return {
        "state": "route_planned",
        "visit_order": [stop.code for stop in route[1:]],
        "tour_length_km": round(_tour_length(route), 4),
        "stops": len(stops),
    }
