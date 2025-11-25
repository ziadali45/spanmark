"""Uplift of buried chambers and approach slabs.

Groundwater lifts empty chambers, culverts, and slabs when
buoyancy beats dead weight; flood season is when the water
table peaks and the structure is lightest. Screening
compares uplift with resisting weight and anchor capacity.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

WATER_DENSITY_KN_M3 = 9.81
# Safety factor against flotation below which anchors or
# ballast stop being optional.
FLOTATION_SAFETY_MIN = 1.2


def uplift_assessment(
    *,
    displaced_volume_m3: float,
    dead_weight_kn: float,
    anchor_capacity_kn: float,
    water_depth_m: float,
    chamber_height_m: float,
) -> dict[str, Any]:
    """Judge flotation safety of one buried chamber."""
    volume = require_positive(displaced_volume_m3, "displaced_volume_m3", max_value=1_000_000.0)
    weight = require_positive(dead_weight_kn, "dead_weight_kn", max_value=10_000_000.0)
    anchors = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=10_000_000.0)
    depth = require_positive(water_depth_m, "water_depth_m", max_value=100.0)
    height = require_positive(chamber_height_m, "chamber_height_m", max_value=100.0)
    submerged = min(depth / height, 1.0)
    uplift = round(WATER_DENSITY_KN_M3 * volume * submerged, 3)
    safety = round((weight + anchors) / uplift, 4) if uplift else 999.0
    state = first_failure_state(
        (safety < 1.0, "flotation"),
        (safety < FLOTATION_SAFETY_MIN, "flotation_safety_thin"),
        (submerged >= 1.0, "fully_submerged"),
    )
    return state_result(
        state,
        uplift_kn=uplift,
        flotation_safety=safety,
        submerged_share=round(submerged, 4),
    )


def ballast_required(
    *,
    displaced_volume_m3: float,
    dead_weight_kn: float,
    anchor_capacity_kn: float,
    target_safety_factor: float,
    ballast_density_kn_m3: float,
) -> dict[str, Any]:
    """Ballast weight and volume to reach a flotation safety target.

    Anchors corrode and dead weight is what it is; ballast
    is the lever left when a chamber must be made heavier
    before flood season. The deficit against the target
    safety factor states both the weight to add and the
    volume it occupies, because a chamber rarely has
    room for the ballast its arithmetic demands.
    """
    volume = require_positive(displaced_volume_m3, "displaced_volume_m3", max_value=1_000_000.0)
    weight = require_finite_range(dead_weight_kn, "dead_weight_kn", 0.0, 10_000_000.0)
    anchors = require_finite_range(anchor_capacity_kn, "anchor_capacity_kn", 0.0, 10_000_000.0)
    target = require_positive(target_safety_factor, "target_safety_factor", max_value=10.0)
    density = require_positive(ballast_density_kn_m3, "ballast_density_kn_m3", max_value=100.0)
    uplift = WATER_DENSITY_KN_M3 * volume
    required_resistance = target * uplift
    deficit = max(required_resistance - weight - anchors, 0.0)
    current_safety = (weight + anchors) / uplift
    state = first_failure_state(
        (current_safety < 1.0, "flotation_without_ballast"),
        (deficit > weight and weight > 0.0, "ballast_exceeds_structure_weight"),
        (deficit > 0.0, "ballast_required_to_reach_target"),
        ok_state="no_ballast_required",
    )
    return state_result(
        state,
        uplift_kn=round(uplift, 3),
        current_safety_factor=round(current_safety, 4),
        ballast_required_kn=round(deficit, 3),
        ballast_volume_m3=round(deficit / density, 3),
    )
