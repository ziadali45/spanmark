"""Emergency access: fire appliances and response times.

Bridges on emergency routes must carry appliances
and keep response times. Axle load and width state
access compliance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def appliance_access(
    *,
    clear_width_m: float,
    headroom_m: float,
    axle_capacity_t: float,
    appliance_axle_t: float = 12.0,
) -> dict[str, Any]:
    """Fire appliance access over a bridge.

    Width, headroom, and axle capacity all govern;
    failure of any blocks the route.
    """
    require_positive_fields(
        clear_width_m=clear_width_m,
        headroom_m=headroom_m,
        axle_capacity_t=axle_capacity_t,
        appliance_axle_t=appliance_axle_t,
    )
    issues = []
    if clear_width_m < 3.7:
        issues.append("width_below_appliance_minimum")
    if headroom_m < 4.0:
        issues.append("headroom_below_appliance_minimum")
    if axle_capacity_t < appliance_axle_t:
        issues.append("axle_capacity_below_appliance")
    state = "emergency_access_blocked" if issues else "emergency_access_adequate"
    return {
        "state": state,
        "issues": issues,
    }


def response_time_impact(
    *,
    normal_route_km: float,
    detour_route_km: float,
    average_speed_kmh: float = 50.0,
    calls_per_year: float = 100.0,
) -> dict[str, Any]:
    """Emergency response delay from bridge closure.

    Extra distance at response speed states added
    minutes per call and annual exposure.
    """
    require_positive_fields(
        normal_route_km=normal_route_km,
        detour_route_km=detour_route_km,
        average_speed_kmh=average_speed_kmh,
        calls_per_year=calls_per_year,
    )
    extra_km = detour_route_km - normal_route_km
    extra_minutes = extra_km / average_speed_kmh * 60.0
    if extra_minutes > 8.0:
        state = "response_delay_critical_temporary_crossing"
    elif extra_minutes > 4.0:
        state = "response_delay_material"
    else:
        state = "response_delay_minor"
    return {
        "state": state,
        "extra_distance_km": round(extra_km, 4),
        "extra_minutes_per_call": round(extra_minutes, 4),
        "annual_delay_hours": round(extra_minutes * calls_per_year / 60.0, 4),
    }
