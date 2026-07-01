"""Flood risk assessment: compensation and resilience.

Bridges in floodplains displace storage and face
flood loads. Compensation volume and resilience
state consent.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def floodplain_compensation(
    *,
    displaced_volume_m3: float,
    compensation_area_m2: float,
    compensation_depth_m: float,
) -> dict[str, Any]:
    """Flood storage compensation balance.

    Level-for-level compensation replaces displaced
    storage; balance states flood risk neutrality.
    """
    require_nonnegative_fields(displaced_volume_m3=displaced_volume_m3)
    require_positive_fields(
        compensation_area_m2=compensation_area_m2,
        compensation_depth_m=compensation_depth_m,
    )
    provided = compensation_area_m2 * compensation_depth_m
    balance = provided - displaced_volume_m3
    ratio = provided / displaced_volume_m3 if displaced_volume_m3 else 1.0
    if balance < 0.0:
        state = "compensation_shortfall_increase_area"
    elif ratio < 1.1:
        state = "compensation_adequate_tight"
    else:
        state = "compensation_generous"
    return {
        "state": state,
        "provided_volume_m3": round(provided, 4),
        "balance_m3": round(balance, 4),
        "compensation_ratio": round(ratio, 4),
    }


def flood_resilience_level(
    *,
    deck_level_m: float,
    design_flood_level_m: float,
    climate_allowance_m: float = 0.3,
    freeboard_required_m: float = 0.6,
) -> dict[str, Any]:
    """Deck freeboard above design flood with climate.

    Freeboard after climate allowance states whether
    the crossing stays open in design events.
    """
    require_positive_fields(deck_level_m=deck_level_m, design_flood_level_m=design_flood_level_m)
    require_nonnegative_fields(
        climate_allowance_m=climate_allowance_m,
        freeboard_required_m=freeboard_required_m,
    )
    freeboard = deck_level_m - design_flood_level_m - climate_allowance_m
    if freeboard < 0.0:
        state = "deck_below_design_flood_raise"
    elif freeboard < freeboard_required_m:
        state = "freeboard_below_standard"
    else:
        state = "flood_resilient"
    return {
        "state": state,
        "freeboard_m": round(freeboard, 4),
    }
