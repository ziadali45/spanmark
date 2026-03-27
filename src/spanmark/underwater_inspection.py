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


def inspection_interval(
    *,
    scour_history_events: int,
    foundation_type: str,
    channel_migration_m_per_year: float,
    years_since_last_inspection: float,
) -> dict[str, Any]:
    """How often a submerged foundation must be inspected.

    Spread footings on erodible beds with a scour
    history earn short intervals; piled foundations in
    stable channels earn long ones. Interval states
    the risk accepted between looks below water.
    """
    if scour_history_events < 0:
        raise ValidationError("scour history must not be negative")
    if channel_migration_m_per_year < 0.0:
        raise ValidationError("channel migration must not be negative")
    if years_since_last_inspection < 0.0:
        raise ValidationError("years since inspection must not be negative")
    base_years = {"spread_footing": 3.0, "piled": 6.0, "rock_socketed": 10.0}.get(foundation_type)
    if base_years is None:
        raise ValidationError(f"unknown foundation type {foundation_type}")
    interval = base_years
    if scour_history_events >= 2:
        interval *= 0.5
    elif scour_history_events == 1:
        interval *= 0.75
    if channel_migration_m_per_year >= 1.0:
        interval *= 0.5
    overdue = years_since_last_inspection > interval
    if overdue and scour_history_events >= 1:
        state = "underwater_inspection_overdue_with_scour_history"
    elif overdue:
        state = "underwater_inspection_overdue"
    else:
        state = "underwater_inspection_current"
    return {
        "state": state,
        "recommended_interval_years": round(interval, 4),
        "years_since_last_inspection": years_since_last_inspection,
        "overdue_by_years": round(max(years_since_last_inspection - interval, 0.0), 4),
    }
