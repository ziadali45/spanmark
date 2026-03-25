"""Noise barriers: shielding neighbours from bridge traffic.

A bridge carries traffic noise across valleys and
into gardens that were quiet before it came. Barrier
height, length, and absorption decide how much
reduction residents actually hear, and wind load
decides whether the barrier itself survives.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def insertion_loss(
    *,
    barrier_height_m: float,
    source_height_m: float,
    receiver_distance_m: float,
    barrier_distance_from_source_m: float,
) -> dict[str, Any]:
    """Noise reduction from a barrier breaking line of sight.

    Reduction grows with the extra path length sound
    must travel over the barrier compared with the
    direct line; a barrier that does not break line of
    sight to the receiver does almost nothing however
    expensive its panels.
    """
    for name, value in (
        ("barrier_height_m", barrier_height_m),
        ("source_height_m", source_height_m),
        ("receiver_distance_m", receiver_distance_m),
        ("barrier_distance_from_source_m", barrier_distance_from_source_m),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    if barrier_distance_from_source_m >= receiver_distance_m:
        raise ValidationError("barrier must sit between source and receiver")
    receiver_height = 1.5
    direct = math.hypot(receiver_distance_m, receiver_height - source_height_m)
    over_barrier = math.hypot(
        barrier_distance_from_source_m, barrier_height_m - source_height_m
    ) + math.hypot(
        receiver_distance_m - barrier_distance_from_source_m,
        barrier_height_m - receiver_height,
    )
    path_difference = over_barrier - direct
    if path_difference <= 0.0:
        loss_db = 0.0
        state = "barrier_does_not_break_line_of_sight"
    else:
        loss_db = min(10.0 * math.log10(3.0 + 40.0 * path_difference), 24.0)
        if loss_db >= 10.0:
            state = "barrier_reduction_substantial"
        elif loss_db >= 5.0:
            state = "barrier_reduction_noticeable"
        else:
            state = "barrier_reduction_marginal"
    return {
        "state": state,
        "path_difference_m": round(path_difference, 4),
        "insertion_loss_db": round(loss_db, 4),
        "perceived_reduction_share": round(1.0 - 2.0 ** (-loss_db / 10.0), 4),
    }


def barrier_wind_load(
    *,
    barrier_height_m: float,
    post_spacing_m: float,
    design_wind_speed_ms: float,
    post_capacity_knm: float,
) -> dict[str, Any]:
    """Wind overturning on barrier posts.

    A tall barrier is a sail on a bridge parapet.
    Wind pressure on the panel area tributary to one
    post, acting at mid-height, states the base moment
    the post and its fixings must carry in the design
    storm without leaning into the carriageway.
    """
    for name, value in (
        ("barrier_height_m", barrier_height_m),
        ("post_spacing_m", post_spacing_m),
        ("design_wind_speed_ms", design_wind_speed_ms),
        ("post_capacity_knm", post_capacity_knm),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    pressure_kpa = 0.000613 * design_wind_speed_ms**2
    tributary_area = barrier_height_m * post_spacing_m
    force_kn = pressure_kpa * tributary_area
    base_moment = force_kn * barrier_height_m / 2.0
    utilisation = base_moment / post_capacity_knm
    if utilisation > 1.0:
        state = "barrier_post_overstressed_in_wind"
    elif utilisation > 0.85:
        state = "barrier_post_wind_margin_thin"
    else:
        state = "barrier_post_wind_adequate"
    return {
        "state": state,
        "wind_pressure_kpa": round(pressure_kpa, 4),
        "force_per_post_kn": round(force_kn, 4),
        "base_moment_knm": round(base_moment, 4),
        "utilisation": round(utilisation, 4),
        "max_post_spacing_m": round(post_spacing_m / utilisation, 4)
        if utilisation > 0.0
        else post_spacing_m,
    }
