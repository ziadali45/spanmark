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
