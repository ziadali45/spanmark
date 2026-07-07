"""Tunnel interface: bridges connecting to tunnel portals.

Portal structures blend bridge and tunnel design.
Ventilation, lighting transition, and fire
separation state interface design.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def lighting_transition(
    *,
    outside_luminance_cd_m2: float,
    tunnel_length_m: float,
    design_speed_kmh: float,
) -> dict[str, Any]:
    """Threshold zone lighting for tunnel portal approach.

    Eyes adapt slowly from bright exterior; threshold
    luminance and zone length state portal lighting.
    """
    require_positive_fields(
        outside_luminance_cd_m2=outside_luminance_cd_m2,
        tunnel_length_m=tunnel_length_m,
        design_speed_kmh=design_speed_kmh,
    )
    threshold_luminance = outside_luminance_cd_m2 * 0.1
    stopping_distance_m = design_speed_kmh / 3.6 * 2.0 + (design_speed_kmh / 3.6) ** 2 / 7.0
    zone_length = min(stopping_distance_m, tunnel_length_m)
    return {
        "state": "threshold_lighting_sized",
        "threshold_luminance_cd_m2": round(threshold_luminance, 4),
        "threshold_zone_length_m": round(zone_length, 4),
    }


def ventilation_demand(
    *,
    tunnel_length_m: float,
    traffic_vehicles_per_hour: float,
    cross_section_area_m2: float,
) -> dict[str, Any]:
    """Fresh air demand for tunnel ventilation.

    Vehicle emissions diluted to safe concentration
    state fan capacity at the portal building.
    """
    require_positive_fields(
        tunnel_length_m=tunnel_length_m,
        traffic_vehicles_per_hour=traffic_vehicles_per_hour,
        cross_section_area_m2=cross_section_area_m2,
    )
    air_changes_per_hour = 6.0 if traffic_vehicles_per_hour > 1000.0 else 3.0
    volume_m3 = tunnel_length_m * cross_section_area_m2
    flow_m3_per_second = volume_m3 * air_changes_per_hour / 3600.0
    if flow_m3_per_second > 200.0:
        state = "ventilation_plant_major"
    elif flow_m3_per_second > 50.0:
        state = "ventilation_plant_material"
    else:
        state = "ventilation_modest"
    return {
        "state": state,
        "airflow_m3_per_second": round(flow_m3_per_second, 4),
        "air_changes_per_hour": air_changes_per_hour,
    }
