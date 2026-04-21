"""Headwalls and wingwalls at culvert ends.

Headwalls retain fill around culvert barrels and
anchor wingwalls that guide flow. Stability against
sliding and overturning decides whether the end
stays square or rotates into the channel.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def wall_stability(
    *,
    wall_weight_kn_per_m: float,
    earth_thrust_kn_per_m: float,
    thrust_height_m: float,
    base_width_m: float,
    friction_coefficient: float = 0.5,
) -> dict[str, Any]:
    """Sliding and overturning factors for a headwall.

    Weight resists both sliding through base friction
    and overturning through its lever arm; thrust
    height decides which failure arrives first.
    """
    require_positive_fields(
        wall_weight_kn_per_m=wall_weight_kn_per_m,
        earth_thrust_kn_per_m=earth_thrust_kn_per_m,
        thrust_height_m=thrust_height_m,
        base_width_m=base_width_m,
        friction_coefficient=friction_coefficient,
    )
    sliding_factor = friction_coefficient * wall_weight_kn_per_m / earth_thrust_kn_per_m
    overturning_factor = (wall_weight_kn_per_m * base_width_m / 2.0) / (
        earth_thrust_kn_per_m * thrust_height_m
    )
    governing = min(sliding_factor, overturning_factor)
    if governing < 1.5:
        state = "headwall_stability_inadequate"
    elif governing < 2.0:
        state = "headwall_stability_marginal"
    else:
        state = "headwall_stable"
    return {
        "state": state,
        "sliding_factor": round(sliding_factor, 4),
        "overturning_factor": round(overturning_factor, 4),
        "governing_factor": round(governing, 4),
    }
