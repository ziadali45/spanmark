"""Wind farm access: blade transport over bridges.

Turbine blades exceed normal abnormal loads.
Blade length, turning, and axle loads state route
feasibility.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def blade_transport_check(
    *,
    blade_length_m: float,
    route_min_radius_m: float,
    bridge_clearance_m: float,
    trailer_deck_height_m: float = 1.0,
) -> dict[str, Any]:
    """Blade transport feasibility over a route.

    Long blades need rear steering and vertical
    clearance; radius states swept path risk.
    """
    require_positive_fields(
        blade_length_m=blade_length_m,
        route_min_radius_m=route_min_radius_m,
        bridge_clearance_m=bridge_clearance_m,
        trailer_deck_height_m=trailer_deck_height_m,
    )
    required_radius = blade_length_m * 0.8
    clearance_margin = bridge_clearance_m - trailer_deck_height_m - 2.5
    if route_min_radius_m < required_radius:
        state = "turning_radius_insufficient_route_change"
    elif clearance_margin < 0.0:
        state = "vertical_clearance_insufficient"
    else:
        state = "blade_transport_feasible"
    return {
        "state": state,
        "required_radius_m": round(required_radius, 4),
        "clearance_margin_m": round(clearance_margin, 4),
    }


def nacelle_axle_loads(
    *,
    nacelle_weight_t: float,
    axle_lines: int,
    bridge_capacity_per_axle_t: float = 15.0,
) -> dict[str, Any]:
    """Axle load distribution for nacelle transport.

    Modular trailer axle lines spread heavy nacelle
    weight; per-axle load states bridge checks.
    """
    require_positive_fields(
        nacelle_weight_t=nacelle_weight_t,
        axle_lines=float(axle_lines),
        bridge_capacity_per_axle_t=bridge_capacity_per_axle_t,
    )
    load_per_axle = nacelle_weight_t / axle_lines
    utilisation = load_per_axle / bridge_capacity_per_axle_t
    if utilisation > 1.0:
        state = "axle_load_exceeds_bridge_add_lines"
    elif utilisation > 0.85:
        state = "axle_load_margin_thin"
    else:
        state = "axle_loads_acceptable"
    return {
        "state": state,
        "load_per_axle_t": round(load_per_axle, 4),
        "utilisation": round(utilisation, 4),
    }
