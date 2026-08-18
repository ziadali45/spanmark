"""Hydrogeology: groundwater flow and dewatering.

Excavations below water table need dewatering
design. Permeability and drawdown state pumping
and settlement risk.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def dewatering_flow(
    *,
    permeability_m_per_second: float,
    drawdown_m: float,
    excavation_radius_m: float,
    influence_radius_m: float = 100.0,
) -> dict[str, Any]:
    """Steady dewatering flow into a circular excavation.

    Permeability dominates pump sizing; flow states
    discharge consent and treatment needs.
    """
    require_positive_fields(
        permeability_m_per_second=permeability_m_per_second,
        drawdown_m=drawdown_m,
        excavation_radius_m=excavation_radius_m,
        influence_radius_m=influence_radius_m,
    )
    flow = (
        2.0
        * math.pi
        * permeability_m_per_second
        * drawdown_m**2
        / math.log(influence_radius_m / excavation_radius_m)
    )
    flow_litres_per_second = flow * 1000.0
    if flow_litres_per_second > 50.0:
        state = "dewatering_flow_large_treatment_needed"
    elif flow_litres_per_second > 10.0:
        state = "dewatering_flow_material"
    else:
        state = "dewatering_flow_small"
    return {
        "state": state,
        "flow_litres_per_second": round(flow_litres_per_second, 4),
        "daily_volume_m3": round(flow * 86400.0, 4),
    }


def drawdown_settlement(
    *,
    drawdown_m: float,
    compressible_thickness_m: float,
    compressibility_per_mpa: float = 0.5,
) -> dict[str, Any]:
    """Ground settlement from groundwater drawdown.

    Lowering water table increases effective stress;
    settlement states damage risk to nearby assets.
    """
    require_positive_fields(
        drawdown_m=drawdown_m,
        compressible_thickness_m=compressible_thickness_m,
        compressibility_per_mpa=compressibility_per_mpa,
    )
    stress_increase_kpa = drawdown_m * 9.81
    settlement_mm = (
        compressibility_per_mpa * (stress_increase_kpa / 1000.0) * compressible_thickness_m * 1000.0
    )
    if settlement_mm > 25.0:
        state = "settlement_damage_risk_recharge_needed"
    elif settlement_mm > 10.0:
        state = "settlement_monitor_neighbours"
    else:
        state = "settlement_minor"
    return {
        "state": state,
        "settlement_mm": round(settlement_mm, 4),
        "stress_increase_kpa": round(stress_increase_kpa, 4),
    }
