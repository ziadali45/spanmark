"""Culvert barrels under approach embankments.

A culvert is the smallest bridge on the network and fails the
same way: water arrives faster than the barrel passes it, the
headwater rises, and the embankment becomes the dam nobody
designed. Inlet control governs when the entrance is the
restriction; outlet control when barrel friction and tailwater
are. Screening both tells maintenance whether clearing the
inlet or relieving the barrel is the work that matters.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.hydraulics import manning_discharge_m3_s
from spanmark.validation import (
    GRAVITY_M_S2,
    circle_area,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Headwater above this multiple of barrel diameter puts the
# approach fill at risk of overtopping in the design event.
HEADWATER_RATIO_LIMIT = 1.2
# Outlet velocity above this scours an unprotected downstream
# bed faster than routine maintenance restores it.
OUTLET_VELOCITY_LIMIT_M_S = 4.5


def barrel_area_m2(diameter_m: float) -> float:
    """Full-bore cross-section of a circular barrel."""
    diameter = require_positive(diameter_m, "diameter_m", max_value=10.0)
    return round(circle_area(diameter), 4)


def inlet_capacity_m3_s(*, diameter_m: float, headwater_m: float) -> float:
    """Inlet-control capacity from the orifice form at headwater.

    The entrance behaves as an orifice once submerged, with a
    discharge coefficient for a square-edged headwall; a flared
    wingwall earns more, and claiming it without the geometry
    would flatter every old barrel on the network.
    """
    area = barrel_area_m2(diameter_m)
    head = require_positive(headwater_m, "headwater_m", max_value=30.0)
    return round(0.6 * area * math.sqrt(2.0 * GRAVITY_M_S2 * head), 3)


def outlet_capacity_m3_s(*, diameter_m: float, slope_m_per_m: float, roughness_n: float) -> float:
    """Outlet-control capacity, Manning flow at full bore.

    Hydraulic radius of a full circular barrel is a quarter of
    its diameter, so capacity follows diameter, grade, and the
    roughness that silt and joint displacement steadily raise.
    """
    diameter = require_positive(diameter_m, "diameter_m", max_value=10.0)
    return manning_discharge_m3_s(
        channel_area_m2=barrel_area_m2(diameter),
        hydraulic_radius_m=diameter / 4.0,
        slope_m_per_m=slope_m_per_m,
        roughness_n=roughness_n,
    )


def culvert_assessment(
    *,
    diameter_m: float,
    design_flow_m3_s: float,
    headwater_m: float,
    slope_m_per_m: float,
    roughness_n: float,
    blockage_pct: float,
) -> dict[str, Any]:
    """Screen a culvert against its design flow and blockage.

    Blockage is applied to both controls because debris at the
    inlet and silt in the barrel rarely arrive separately, and
    the governing capacity is the smaller of the two.
    """
    diameter = require_positive(diameter_m, "diameter_m", max_value=10.0)
    flow = require_positive(design_flow_m3_s, "design_flow_m3_s", max_value=10_000.0)
    headwater = require_positive(headwater_m, "headwater_m", max_value=30.0)
    blockage = require_finite_range(blockage_pct, "blockage_pct", 0.0, 95.0)
    clear = 1.0 - blockage / 100.0
    inlet = round(inlet_capacity_m3_s(diameter_m=diameter, headwater_m=headwater) * clear, 3)
    outlet = round(
        outlet_capacity_m3_s(
            diameter_m=diameter, slope_m_per_m=slope_m_per_m, roughness_n=roughness_n
        )
        * clear,
        3,
    )
    governing = min(inlet, outlet)
    velocity = round(flow / barrel_area_m2(diameter), 3)
    state = first_failure_state(
        (governing < flow, "undersized"),
        (headwater / diameter > HEADWATER_RATIO_LIMIT, "headwater_high"),
        (velocity > OUTLET_VELOCITY_LIMIT_M_S, "outlet_scour_risk"),
        ok_state="adequate",
    )
    return state_result(
        state,
        inlet_capacity_m3_s=inlet,
        outlet_capacity_m3_s=outlet,
        governing_capacity_m3_s=governing,
        control="inlet" if inlet <= outlet else "outlet",
        headwater_ratio=round(headwater / diameter, 3),
        outlet_velocity_m_s=velocity,
    )
