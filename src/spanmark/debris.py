"""Debris rafts against piers: blockage, drag, and afflux.

Floodwater carries trees and wreckage that raft against a
pier nose, widening the obstruction the flow must pass.
The raft raises upstream level (afflux), multiplies the
drag on the pier, and deepens local scour, so a modest
raft on a narrow waterway is a hydraulic event, not
housekeeping. Screening states the blockage share, the
drag the raft adds, and the afflux it explains.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_below,
    require_finite_range,
    require_positive,
    state_result,
)

WATER_DENSITY_KG_M3 = 1000.0
# Raft drag coefficient for a porous tangle of timber and
# wreckage; below a solid plate, well above a clean nose.
RAFT_DRAG_COEFFICIENT = 1.4
# Blockage share of the waterway beyond which afflux and
# scour stop being second-order effects.
BLOCKAGE_ALERT_SHARE = 0.10
BLOCKAGE_SEVERE_SHARE = 0.25


def raft_drag_kn(
    *, raft_width_m: float, submerged_depth_m: float, flow_velocity_m_s: float
) -> float:
    """Steady drag on a debris raft, kilonewtons.

    Drag follows velocity squared over the raft's submerged
    face, so the same raft in a flood twice as fast pulls
    four times as hard on the pier it is wedged against.
    """
    width = require_finite_range(raft_width_m, "raft_width_m", 0.0, 500.0)
    depth = require_positive(submerged_depth_m, "submerged_depth_m", max_value=100.0)
    velocity = require_finite_range(flow_velocity_m_s, "flow_velocity_m_s", 0.0, 20.0)
    force_n = 0.5 * WATER_DENSITY_KG_M3 * RAFT_DRAG_COEFFICIENT * width * depth * velocity**2
    return round(force_n / 1000.0, 2)


def blockage_assessment(
    *,
    waterway_width_m: float,
    pier_width_m: float,
    raft_width_m: float,
    submerged_depth_m: float,
    flow_velocity_m_s: float,
    pier_drag_capacity_kn: float,
) -> dict[str, Any]:
    """Screen a debris raft for blockage share and pier drag.

    The pier alone blocks its own width; the raft adds its
    width beside it. Afflux is estimated from the velocity
    head the constriction adds, the same head that lifts
    water against the deck soffit upstream.
    """
    waterway = require_positive(waterway_width_m, "waterway_width_m", max_value=10_000.0)
    pier = require_positive(pier_width_m, "pier_width_m", max_value=100.0)
    require_below(pier, "pier_width_m", waterway, "waterway_width_m")
    raft = require_finite_range(raft_width_m, "raft_width_m", 0.0, 500.0)
    capacity = require_positive(pier_drag_capacity_kn, "pier_drag_capacity_kn", max_value=1e7)
    blocked = pier + raft
    blockage_share = blocked / waterway
    drag = raft_drag_kn(
        raft_width_m=raft,
        submerged_depth_m=submerged_depth_m,
        flow_velocity_m_s=flow_velocity_m_s,
    )
    constriction = 1.0 / max(1.0 - blockage_share, 0.01) ** 2 - 1.0
    afflux_m = round(constriction * flow_velocity_m_s**2 / (2.0 * GRAVITY_M_S2), 3)
    state = first_failure_state(
        (drag > capacity, "drag_exceeds_capacity"),
        (blockage_share > BLOCKAGE_SEVERE_SHARE, "blockage_severe"),
        (blockage_share > BLOCKAGE_ALERT_SHARE, "blockage_alert"),
        ok_state="blockage_acceptable",
    )
    return state_result(
        state,
        blocked_width_m=round(blocked, 2),
        blockage_share=round(blockage_share, 4),
        raft_drag_kn=drag,
        drag_utilisation=round(drag / capacity, 4),
        afflux_m=afflux_m,
    )


def clearance_assessment(
    *,
    raft_top_m: float,
    soffit_m: float,
    water_level_m: float,
    forecast_rise_m: float,
) -> dict[str, Any]:
    """Screen whether a rising flood floats the raft into the deck.

    A raft pinned at the pier rises with the water; the gap
    that matters is between its top at forecast level and
    the soffit, because debris striking the deck edge is
    how parapets and bearings get their flood damage.
    """
    top = require_finite_range(raft_top_m, "raft_top_m", -50.0, 200.0)
    soffit = require_finite_range(soffit_m, "soffit_m", -50.0, 200.0)
    level = require_finite_range(water_level_m, "water_level_m", -50.0, 200.0)
    rise = require_finite_range(forecast_rise_m, "forecast_rise_m", 0.0, 50.0)
    forecast_top = top + rise
    forecast_freeboard = soffit - forecast_top
    state = first_failure_state(
        (level >= soffit, "soffit_submerged"),
        (forecast_freeboard <= 0, "raft_strikes_deck"),
        (forecast_freeboard < 0.5, "raft_clearance_low"),
        ok_state="raft_clearance_adequate",
    )
    return state_result(
        state,
        freeboard_now_m=round(soffit - top, 3),
        forecast_raft_top_m=round(forecast_top, 3),
        forecast_freeboard_m=round(forecast_freeboard, 3),
    )


def removal_assessment(
    *,
    raft_width_m: float,
    raft_length_m: float,
    submerged_depth_m: float,
    flow_velocity_m_s: float,
    crane_capacity_kn: float,
    winch_capacity_kn: float,
) -> dict[str, Any]:
    """Screen clearing a raft by crane lift or winch pull.

    A waterlogged raft weighs its displaced volume and
    pulls with the current while it is still wedged; the
    smaller of crane and winch capacity governs which
    method the crew can actually use.
    """
    width = require_finite_range(raft_width_m, "raft_width_m", 0.0, 500.0)
    length = require_positive(raft_length_m, "raft_length_m", max_value=500.0)
    depth = require_positive(submerged_depth_m, "submerged_depth_m", max_value=100.0)
    crane = require_positive(crane_capacity_kn, "crane_capacity_kn", max_value=100_000.0)
    winch = require_positive(winch_capacity_kn, "winch_capacity_kn", max_value=100_000.0)
    weight_kn = width * length * depth * WATER_DENSITY_KG_M3 * GRAVITY_M_S2 / 1000.0
    drag = raft_drag_kn(
        raft_width_m=width,
        submerged_depth_m=depth,
        flow_velocity_m_s=flow_velocity_m_s,
    )
    lift_demand = weight_kn * 1.25
    pull_demand = drag * 1.5
    state = first_failure_state(
        (width == 0, "no_raft"),
        (lift_demand > crane and pull_demand > winch, "removal_plant_insufficient"),
        (lift_demand > crane, "winch_pull_only"),
        (pull_demand > winch, "crane_lift_only"),
        ok_state="removal_feasible",
    )
    return state_result(
        state,
        raft_weight_kn=round(weight_kn, 2),
        lift_demand_kn=round(lift_demand, 2),
        pull_demand_kn=round(pull_demand, 2),
    )
