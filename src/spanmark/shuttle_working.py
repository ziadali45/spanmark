"""Shuttle working: alternating traffic through one lane.

Temporary signals alternate directions through a
single lane past works. Cycle time from shuttle
length and clearance states capacity per direction.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def shuttle_capacity(
    *,
    shuttle_length_m: float,
    vehicle_speed_kmh: float,
    green_seconds: float,
    saturation_flow_per_hour: float = 1800.0,
) -> dict[str, Any]:
    """Capacity per direction under shuttle signal control.

    Clearance time while the shuttle empties is lost
    to both directions; long shuttles strangle
    capacity however green time is split.
    """
    require_positive_fields(
        shuttle_length_m=shuttle_length_m,
        vehicle_speed_kmh=vehicle_speed_kmh,
        green_seconds=green_seconds,
        saturation_flow_per_hour=saturation_flow_per_hour,
    )
    clearance_seconds = shuttle_length_m / (vehicle_speed_kmh / 3.6)
    cycle_seconds = 2.0 * (green_seconds + clearance_seconds)
    capacity = saturation_flow_per_hour * green_seconds / cycle_seconds
    if capacity < 400.0:
        state = "shuttle_capacity_low_delays_expected"
    elif capacity < 700.0:
        state = "shuttle_capacity_moderate"
    else:
        state = "shuttle_capacity_adequate"
    return {
        "state": state,
        "clearance_seconds": round(clearance_seconds, 4),
        "cycle_seconds": round(cycle_seconds, 4),
        "capacity_per_direction_per_hour": round(capacity, 4),
    }
