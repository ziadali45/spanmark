"""Launching gantries: span-by-span erection machines.

Gantries carry segments over completed spans.
Gantry weight, cycle, and wind limits state
erection feasibility.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def gantry_reaction(
    *,
    gantry_weight_t: float,
    segment_weight_t: float,
    support_count: int = 2,
) -> dict[str, Any]:
    """Support reaction under gantry plus segment.

    Reactions on completed deck state local
    strengthening or load spreading needed.
    """
    require_positive_fields(
        gantry_weight_t=gantry_weight_t,
        segment_weight_t=segment_weight_t,
        support_count=float(support_count),
    )
    total_t = gantry_weight_t + segment_weight_t
    reaction_t = total_t / support_count
    reaction_kn = reaction_t * 9.81
    if reaction_t > 400.0:
        state = "gantry_reaction_heavy_check_deck"
    elif reaction_t > 250.0:
        state = "gantry_reaction_material"
    else:
        state = "gantry_reaction_moderate"
    return {
        "state": state,
        "reaction_per_support_t": round(reaction_t, 4),
        "reaction_kn": round(reaction_kn, 4),
    }


def wind_operating_limit(
    *,
    wind_speed_m_s: float,
    segment_sail_area_m2: float,
    crane_capacity_share_used: float,
) -> dict[str, Any]:
    """Wind limit for segment lifting operations.

    Sail area and capacity utilisation state when
    lifts must stop for wind.
    """
    require_nonnegative_fields(wind_speed_m_s=wind_speed_m_s)
    require_positive_fields(segment_sail_area_m2=segment_sail_area_m2)
    if not 0.0 <= crane_capacity_share_used <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("capacity share must be in [0, 1]")
    wind_force_kn = 0.5 * 1.225 * wind_speed_m_s**2 * segment_sail_area_m2 / 1000.0
    if wind_speed_m_s > 15.0 or crane_capacity_share_used > 0.9:
        state = "lifting_suspended"
    elif wind_speed_m_s > 10.0:
        state = "lifting_caution_monitor_gusts"
    else:
        state = "lifting_permitted"
    return {
        "state": state,
        "wind_force_kn": round(wind_force_kn, 4),
    }
