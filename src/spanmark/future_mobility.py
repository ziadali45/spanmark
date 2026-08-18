"""Future mobility: autonomous vehicles and platooning.

Autonomous trucks platoon with tight headways that
change bridge loading. Platoon load and lane
position state design implications.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def platoon_loading(
    *,
    trucks_in_platoon: int,
    truck_weight_t: float,
    headway_m: float,
    span_m: float,
) -> dict[str, Any]:
    """Simultaneous platoon load on a bridge span.

    Tight headways pack more trucks on span than
    human driving; load states rating implication.
    """
    require_positive_fields(
        trucks_in_platoon=float(trucks_in_platoon),
        truck_weight_t=truck_weight_t,
        headway_m=headway_m,
        span_m=span_m,
    )
    truck_length_m = 16.5
    platoon_length = trucks_in_platoon * truck_length_m + (trucks_in_platoon - 1) * headway_m
    trucks_on_span = min(trucks_in_platoon, int(span_m / (truck_length_m + headway_m)) + 1)
    load_on_span_t = trucks_on_span * truck_weight_t
    if load_on_span_t > 300.0:
        state = "platoon_load_exceeds_conventional_rating"
    elif load_on_span_t > 200.0:
        state = "platoon_load_material_review_rating"
    else:
        state = "platoon_load_within_rating"
    return {
        "state": state,
        "platoon_length_m": round(platoon_length, 4),
        "trucks_on_span": trucks_on_span,
        "load_on_span_t": round(load_on_span_t, 4),
    }


def lane_position_wear(
    *,
    lateral_wander_m: float,
    lane_width_m: float = 3.65,
) -> dict[str, Any]:
    """Deck wear concentration from precise lane keeping.

    Autonomous vehicles track identical lines,
    concentrating wheel wear and fatigue.
    """
    require_positive_fields(lateral_wander_m=lateral_wander_m, lane_width_m=lane_width_m)
    concentration = lane_width_m / max(lateral_wander_m, 0.05)
    if concentration > 20.0:
        state = "wear_highly_concentrated_design_for_channelisation"
    elif concentration > 8.0:
        state = "wear_concentrated"
    else:
        state = "wear_distributed"
    return {
        "state": state,
        "concentration_factor": round(concentration, 4),
    }
