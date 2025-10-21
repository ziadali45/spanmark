"""Inspection routing: ordering bridge visits into one tour.

A crew day is mostly windscreen time when visits are taken in
register order. Ordering stops by nearest neighbour and then
untangling crossings with 2-opt swaps recovers a large share
of that driving without pretending to solve the travelling
salesman problem exactly. Distances are straight-line
kilometres between stated coordinates, so the tour is a
planning order, not a satnav route; rivers, one-way systems,
and which bank the access track sits on still belong to the
crew leader. The saving against register order is reported
beside the tour so the claim can be checked, not believed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, state_result


def _distance_km(first: tuple[float, float], second: tuple[float, float]) -> float:
    """Straight-line distance between two coordinate pairs."""
    return math.hypot(first[0] - second[0], first[1] - second[1])


def _tour_length_km(order: list[int], points: list[tuple[float, float]]) -> float:
    """Closed tour length: every leg plus the return to depot."""
    stops = [points[index] for index in order]
    return sum(_distance_km(a, b) for a, b in zip(stops, stops[1:] + stops[:1], strict=True))


def _nearest_neighbour_order(points: list[tuple[float, float]]) -> list[int]:
    """Greedy order from the depot, always to the closest unvisited."""
    unvisited = set(range(1, len(points)))
    order = [0]
    while unvisited:
        current = points[order[-1]]
        nearest = min(unvisited, key=lambda index: _distance_km(current, points[index]))
        order.append(nearest)
        unvisited.remove(nearest)
    return order


def _two_opt(order: list[int], points: list[tuple[float, float]]) -> list[int]:
    """Untangle crossings by reversing tour segments while it helps.

    Any crossing pair of legs can be shortened by reversing
    the segment between them; repeating until no reversal
    improves the tour leaves a locally optimal order. The
    depot stays first so the crew still starts at base.
    """
    improved = True
    while improved:
        improved = False
        for start in range(1, len(order) - 1):
            for end in range(start + 1, len(order)):
                candidate = order[:start] + order[start : end + 1][::-1] + order[end + 1 :]
                if _tour_length_km(candidate, points) < _tour_length_km(order, points) - 1e-9:
                    order = candidate
                    improved = True
    return order


def inspection_tour(points: list[tuple[float, float]]) -> dict[str, Any]:
    """Order bridge visits from a depot, with the saving stated.

    The first point is the depot; the rest are bridges in
    register order. Register order length is the honest
    baseline because that is the order a crew inherits from
    the asset list, and the saving share against it says
    whether replanning the day is worth an argument.
    """
    if len(points) < 2:
        raise ValidationError("a tour needs a depot and at least one bridge")
    for x_km, y_km in points:
        if not (math.isfinite(x_km) and math.isfinite(y_km)):
            raise ValidationError("tour coordinates must be finite kilometres")
    register_order = list(range(len(points)))
    register_km = _tour_length_km(register_order, points)
    greedy_order = _nearest_neighbour_order(points)
    tour_order = _two_opt(greedy_order, points)
    tour_km = _tour_length_km(tour_order, points)
    saving_share = (register_km - tour_km) / register_km if register_km else 0.0
    if saving_share >= 0.25:
        state = "reordering_saves_a_quarter_of_driving"
    elif saving_share >= 0.1:
        state = "reordering_worth_doing"
    elif saving_share > 0.0:
        state = "register_order_nearly_optimal"
    else:
        state = "register_order_already_optimal"
    return state_result(
        state,
        visit_order=tour_order,
        tour_km=round(tour_km, 3),
        register_order_km=round(register_km, 3),
        saving_share=round(saving_share, 4),
        bridges=len(points) - 1,
    )


def tour_day_feasibility(
    *,
    bridges_to_visit: int,
    tour_km: float,
    inspection_hours_per_bridge: float,
    driving_speed_kmh: float,
    working_hours: float,
    access_setup_hours_per_bridge: float,
) -> dict[str, Any]:
    """Whether an inspection tour fits the working day it assumes.

    Route optimisation minimises kilometres, but the
    day is spent in inspections and access setup, not
    driving. A tour that fits on distance and overruns
    on hours produces rushed last inspections — the
    ones whose findings nobody trusts. Setup share
    states whether better access planning or fewer
    bridges per day is the honest fix.
    """
    bridges = require_finite_range(float(bridges_to_visit), "bridges_to_visit", 1.0, 100_000.0)
    distance = require_finite_range(tour_km, "tour_km", 0.0, 100_000.0)
    inspection = require_finite_range(
        inspection_hours_per_bridge, "inspection_hours_per_bridge", 0.0, 100.0
    )
    speed = require_finite_range(driving_speed_kmh, "driving_speed_kmh", 1.0, 200.0)
    working = require_finite_range(working_hours, "working_hours", 1.0, 24.0)
    setup = require_finite_range(
        access_setup_hours_per_bridge, "access_setup_hours_per_bridge", 0.0, 100.0
    )
    driving_hours = distance / speed
    site_hours = bridges * (inspection + setup)
    total = driving_hours + site_hours
    setup_share = bridges * setup / total if total else 0.0
    if total > working * 1.25:
        verdict = "tour_overruns_day_badly_split_it"
    elif total > working:
        verdict = "tour_overruns_working_day"
    elif setup_share >= 0.4:
        verdict = "setup_dominates_tour_day"
    elif total >= working * 0.9:
        verdict = "tour_fits_without_slack"
    else:
        verdict = "tour_day_feasible"
    return state_result(
        verdict,
        total_hours=round(total, 2),
        driving_hours=round(driving_hours, 2),
        site_hours=round(site_hours, 2),
        setup_share=round(setup_share, 4),
    )
