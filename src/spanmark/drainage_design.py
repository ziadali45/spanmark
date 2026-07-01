"""Drainage design: attenuation and discharge consent.

Highway drainage must not flood neighbours.
Attenuation storage and discharge rates state
consent compliance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def attenuation_volume(
    *,
    impermeable_area_m2: float,
    design_rainfall_mm: float,
    allowable_discharge_litres_per_second: float,
    storm_duration_hours: float = 1.0,
) -> dict[str, Any]:
    """Attenuation storage for greenfield discharge rate.

    Inflow volume less permitted outflow during the
    storm states storage pond or tank size.
    """
    require_positive_fields(
        impermeable_area_m2=impermeable_area_m2,
        design_rainfall_mm=design_rainfall_mm,
        allowable_discharge_litres_per_second=allowable_discharge_litres_per_second,
        storm_duration_hours=storm_duration_hours,
    )
    inflow_m3 = impermeable_area_m2 * design_rainfall_mm / 1000.0
    outflow_m3 = allowable_discharge_litres_per_second * storm_duration_hours * 3.6
    storage_m3 = max(inflow_m3 - outflow_m3, 0.0)
    if storage_m3 > 500.0:
        state = "attenuation_pond_required"
    elif storage_m3 > 50.0:
        state = "attenuation_tank_required"
    else:
        state = "attenuation_minor"
    return {
        "state": state,
        "inflow_volume_m3": round(inflow_m3, 4),
        "storage_required_m3": round(storage_m3, 4),
    }


def pipe_capacity(
    *,
    diameter_mm: float,
    gradient_share: float,
    roughness_coefficient: float = 0.013,
) -> dict[str, Any]:
    """Full-bore pipe capacity by Manning equation.

    Diameter and gradient state carrier drain size
    for deck runoff.
    """
    require_positive_fields(
        diameter_mm=diameter_mm,
        gradient_share=gradient_share,
        roughness_coefficient=roughness_coefficient,
    )
    import math

    diameter_m = diameter_mm / 1000.0
    area_m2 = math.pi * diameter_m**2 / 4.0
    hydraulic_radius = diameter_m / 4.0
    velocity = (1.0 / roughness_coefficient) * hydraulic_radius ** (2.0 / 3.0) * gradient_share**0.5
    flow_litres_per_second = velocity * area_m2 * 1000.0
    return {
        "state": "pipe_capacity_calculated",
        "velocity_m_per_second": round(velocity, 4),
        "flow_litres_per_second": round(flow_litres_per_second, 4),
    }
