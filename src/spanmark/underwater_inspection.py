"""Underwater inspection: seeing what the river hides.

Piers and abutments below water deteriorate unseen:
scour, undermining, and debris damage announce
themselves late. Dive and sonar inspection planning
states coverage, visibility limits, and how often
each foundation must be looked at given its scour
history.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def dive_plan(
    *,
    piers_in_water: int,
    pier_perimeter_m: float,
    water_depth_m: float,
    visibility_m: float,
    dive_team_hours_per_day: float = 6.0,
) -> dict[str, Any]:
    """Diver days to inspect submerged foundations.

    Coverage rate collapses in poor visibility: a
    diver who can see half a metre inspects by touch.
    Plan duration from perimeter, depth band, and
    visibility so the programme funds the inspection
    that actually happens underwater.
    """
    if piers_in_water < 1:
        raise ValidationError("piers in water must be at least one")
    for name, value in (
        ("pier_perimeter_m", pier_perimeter_m),
        ("water_depth_m", water_depth_m),
        ("visibility_m", visibility_m),
        ("dive_team_hours_per_day", dive_team_hours_per_day),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    depth_bands = max(int(water_depth_m // 3.0) + 1, 1)
    metres_per_hour = 12.0 * min(visibility_m, 3.0) / 3.0
    total_metres = piers_in_water * pier_perimeter_m * depth_bands
    hours = total_metres / metres_per_hour
    days = hours / dive_team_hours_per_day
    if visibility_m < 0.5:
        state = "visibility_too_poor_for_visual_inspection"
    elif days > 10.0:
        state = "dive_campaign_extended"
    else:
        state = "dive_plan_feasible"
    return {
        "state": state,
        "depth_bands_per_pier": depth_bands,
        "inspection_metres": round(total_metres, 4),
        "diver_hours": round(hours, 4),
        "team_days": round(days, 4),
        "sonar_recommended": visibility_m < 1.0,
    }
