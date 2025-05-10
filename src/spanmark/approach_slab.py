"""Approach slab rotation and the bump at the bridge end.

The approach fill settles, the bridge does not, and the
slab bridging them rotates into a ramp drivers feel as
a bump and joints feel as impact. Screening rotation,
void beneath the slab, and impact factor names whether
relevelling or reconstruction is the honest repair.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Rotation beyond this grade change is felt as a bump
# and amplifies axle impact on the joint.
ROTATION_LIMIT = 0.01


def rotation(*, settlement_mm: float, slab_length_m: float) -> float:
    """Slab rotation from differential settlement at its end."""
    settlement = require_finite_range(settlement_mm, "settlement_mm", 0.0, 5_000.0)
    length = require_positive(slab_length_m, "slab_length_m", max_value=50.0)
    return round(settlement / (length * 1_000.0), 6)


def approach_slab_assessment(
    *,
    settlement_mm: float,
    slab_length_m: float,
    void_depth_mm: float,
    slab_thickness_mm: float,
    axle_load_kn: float,
    impact_factor: float,
    joint_capacity_kn: float,
) -> dict[str, Any]:
    """Screen rotation, void support, and joint impact."""
    void = require_finite_range(void_depth_mm, "void_depth_mm", 0.0, 5_000.0)
    thickness = require_positive(slab_thickness_mm, "slab_thickness_mm", max_value=2_000.0)
    axle = require_positive(axle_load_kn, "axle_load_kn", max_value=1_000.0)
    impact = require_finite_range(impact_factor, "impact_factor", 1.0, 3.0)
    capacity = require_positive(joint_capacity_kn, "joint_capacity_kn", max_value=10_000.0)
    rot = rotation(settlement_mm=settlement_mm, slab_length_m=slab_length_m)
    joint_load = axle * impact
    state = first_failure_state(
        (void > thickness, "void_exceeds_slab_thickness"),
        (joint_load > capacity, "joint_impact_exceeded"),
        (rot > ROTATION_LIMIT, "rotation_bump"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        rotation=rot,
        grade_change_deg=round(math.degrees(math.atan(rot)), 4),
        joint_load_kn=round(joint_load, 4),
    )
