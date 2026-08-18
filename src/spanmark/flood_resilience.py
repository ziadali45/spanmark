"""Flood resilience: deck levels against flood water.

Freeboard, approach flooding, and debris blockage
decide whether a crossing survives the design
flood open, closed, or damaged.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def freeboard_assessment(
    *,
    deck_soffit_level_m: float,
    design_flood_level_m: float,
    debris_depth_m: float = 0.5,
    wave_height_m: float = 0.3,
) -> dict[str, Any]:
    """Freeboard between flood water and deck soffit.

    Debris and waves eat nominal freeboard; effective
    clearance states whether the deck stays dry or
    takes hydrodynamic load.
    """
    require_nonnegative_fields(debris_depth_m=debris_depth_m, wave_height_m=wave_height_m)
    nominal = deck_soffit_level_m - design_flood_level_m
    effective = nominal - debris_depth_m - wave_height_m
    if effective < 0.0:
        state = "deck_submerged_in_design_flood"
    elif effective < 0.5:
        state = "freeboard_marginal"
    elif effective < 1.0:
        state = "freeboard_adequate"
    else:
        state = "freeboard_ample"
    return {
        "state": state,
        "nominal_freeboard_m": round(nominal, 4),
        "effective_freeboard_m": round(effective, 4),
    }


def blockage_afflux(
    *,
    blockage_share: float,
    approach_velocity_ms: float,
    pier_width_m: float,
    channel_width_m: float,
) -> dict[str, Any]:
    """Afflux rise from debris blockage at piers.

    Blocked waterway area raises upstream level;
    afflux states how much freeboard debris steals
    during the flood peak.
    """
    from spanmark.errors import ValidationError

    if not 0.0 <= blockage_share < 1.0:
        raise ValidationError("blockage share must be in [0, 1)")
    require_positive_fields(
        approach_velocity_ms=approach_velocity_ms,
        pier_width_m=pier_width_m,
        channel_width_m=channel_width_m,
    )
    velocity_head = approach_velocity_ms**2 / (2.0 * 9.81)
    afflux = velocity_head * (1.0 / (1.0 - blockage_share) ** 2 - 1.0)
    pier_blockage_share = pier_width_m / channel_width_m
    if afflux > 0.5:
        state = "afflux_severe_clear_debris"
    elif afflux > 0.2:
        state = "afflux_material"
    else:
        state = "afflux_minor"
    return {
        "state": state,
        "afflux_m": round(afflux, 4),
        "pier_blockage_share": round(pier_blockage_share, 4),
    }
