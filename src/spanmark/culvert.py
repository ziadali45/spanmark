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
    lookup_table_value,
    require_count,
    require_finite_range,
    require_percent,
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


# Debris screen types and the share of barrel area they
# block when clean: bars stop logs and tax every flood,
# which is the trade a screen exists to make openly.
SCREEN_BLOCKAGE_SHARE = {
    "vertical_bars": 0.15,
    "inclined_grille": 0.20,
    "trash_rack": 0.25,
    "no_screen": 0.0,
}
# Screen inclination that sheds debris upward instead of
# pinning it flat against the bars, degrees from vertical.
SCREEN_SHED_ANGLE_DEG = 30.0


def debris_screen_assessment(
    *,
    screen_kind: str,
    barrel_diameter_m: float,
    design_flow_m3_s: float,
    debris_blockage_pct: float,
    screen_angle_deg: float,
    cleaning_interval_months: int,
) -> dict[str, Any]:
    """Debris screen blockage against barrel capacity and cleaning.

    A screen trades a known area loss for protection
    against the log that plugs the barrel outright. Clean
    blockage, debris already matted, and the cleaning
    interval together state whether the trade still holds
    in the design flood.
    """
    clean, known = lookup_table_value(SCREEN_BLOCKAGE_SHARE, screen_kind, "no_screen")
    diameter = require_positive(barrel_diameter_m, "barrel_diameter_m", max_value=20.0)
    flow = require_finite_range(design_flow_m3_s, "design_flow_m3_s", 0.0, 1_000.0)
    debris = require_percent(debris_blockage_pct, "debris_blockage_pct")
    angle = require_finite_range(screen_angle_deg, "screen_angle_deg", 0.0, 90.0)
    interval = require_count(
        cleaning_interval_months, "cleaning_interval_months", max_count=120, min_count=0
    )
    open_share = (1.0 - clean) * (1.0 - debris / 100.0)
    open_area = barrel_area_m2(diameter) * open_share
    approach_velocity = flow / open_area if open_area > 0 else 99.0
    state = first_failure_state(
        (not known, "screen_type_unknown_no_screen_assumed"),
        (open_share < 0.5, "screen_and_debris_halve_barrel"),
        (approach_velocity > OUTLET_VELOCITY_LIMIT_M_S, "screen_velocity_pins_debris"),
        (screen_kind != "no_screen" and angle < SCREEN_SHED_ANGLE_DEG, "screen_too_flat_to_shed"),
        (interval > 12, "cleaning_interval_over_a_year"),
        (debris >= 30.0, "debris_mat_needs_clearing"),
        ok_state="screen_trade_holds",
    )
    return state_result(
        state,
        screen_kind=screen_kind,
        open_area_share=round(open_share, 4),
        open_area_m2=round(open_area, 3),
        approach_velocity_m_s=round(approach_velocity, 3),
        cleaning_interval_months=interval,
    )
