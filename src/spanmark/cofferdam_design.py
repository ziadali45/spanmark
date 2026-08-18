"""Cofferdam design: sheet pile cells and pumping.

Cofferdams create dry work areas in water.
Hydrostatic load, seepage, and pumping state
design adequacy.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def hydrostatic_load(
    *,
    water_depth_m: float,
    wall_length_m: float,
    internal_water_depth_m: float = 0.0,
) -> dict[str, Any]:
    """Net hydrostatic thrust on cofferdam wall.

    Differential head between river and dry interior
    states waler and strut loads.
    """
    require_positive_fields(water_depth_m=water_depth_m, wall_length_m=wall_length_m)
    external_thrust = 0.5 * 9.81 * water_depth_m**2
    internal_thrust = 0.5 * 9.81 * internal_water_depth_m**2
    net_per_metre = external_thrust - internal_thrust
    total_kn = net_per_metre * wall_length_m
    if water_depth_m > 8.0:
        state = "deep_water_cofferdam_major_design"
    elif water_depth_m > 4.0:
        state = "cofferdam_substantial"
    else:
        state = "cofferdam_modest"
    return {
        "state": state,
        "net_thrust_kn_per_metre": round(net_per_metre, 4),
        "total_thrust_kn": round(total_kn, 4),
    }


def seepage_pumping(
    *,
    permeability_m_per_second: float,
    head_difference_m: float,
    flow_path_m: float,
    base_area_m2: float,
) -> dict[str, Any]:
    """Seepage inflow under cofferdam requiring pumping.

    Darcy flow under sheet pile toe states pump
    capacity and piping risk.
    """
    require_positive_fields(
        permeability_m_per_second=permeability_m_per_second,
        head_difference_m=head_difference_m,
        flow_path_m=flow_path_m,
        base_area_m2=base_area_m2,
    )
    hydraulic_gradient = head_difference_m / flow_path_m
    flow_m3_per_second = permeability_m_per_second * hydraulic_gradient * base_area_m2
    flow_litres = flow_m3_per_second * 1000.0
    if hydraulic_gradient > 0.8:
        state = "piping_risk_deepen_toe"
    elif flow_litres > 50.0:
        state = "pumping_demand_large"
    else:
        state = "seepage_manageable"
    return {
        "state": state,
        "hydraulic_gradient": round(hydraulic_gradient, 4),
        "seepage_litres_per_second": round(flow_litres, 4),
    }
