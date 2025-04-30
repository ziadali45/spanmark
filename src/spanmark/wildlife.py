"""Wildlife crossing structures under approach roads.

Animals judge an underpass by openness — width and
height against length — and by whether cover, dry
ground, and quiet lead them in. A structure that is
technically passable but dark, flooded, or fenced off
from habitat is a culvert with good intentions.
Screening openness, dry path, and fencing names whether
the crossing connects populations or decorates a plan.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Openness below this deters large mammals whatever the
# structure's nominal dimensions claim.
OPENNESS_MIN = 0.75


def openness_ratio(*, width_m: float, height_m: float, length_m: float) -> float:
    """Width times height over length, the animal's-eye view.

    Long low structures read as tunnels with no visible
    exit; openness captures the reluctance that raw
    cross-section area misses entirely.
    """
    width = require_positive(width_m, "width_m", max_value=100.0)
    height = require_positive(height_m, "height_m", max_value=30.0)
    length = require_positive(length_m, "length_m", max_value=500.0)
    return round(width * height / length, 4)


def wildlife_assessment(
    *,
    width_m: float,
    height_m: float,
    length_m: float,
    dry_path_width_m: float,
    flood_depth_m: float,
    fence_share: float,
    cover_share: float,
) -> dict[str, Any]:
    """Screen openness, dry passage, fencing, and cover."""
    dry = require_finite_range(dry_path_width_m, "dry_path_width_m", 0.0, 100.0)
    flood = require_finite_range(flood_depth_m, "flood_depth_m", 0.0, 30.0)
    fence = require_finite_range(fence_share, "fence_share", 0.0, 1.0)
    cover = require_finite_range(cover_share, "cover_share", 0.0, 1.0)
    openness = openness_ratio(width_m=width_m, height_m=height_m, length_m=length_m)
    state = first_failure_state(
        (openness < OPENNESS_MIN, "openness_too_low"),
        (flood >= height_m, "structure_flooded"),
        (dry < 1.0, "no_dry_path"),
        (fence < 0.9, "fencing_incomplete"),
        (cover < 0.3, "entrance_cover_sparse"),
        ok_state="acceptable",
    )
    return state_result(state, openness_ratio=openness)


def fence_assessment(
    *,
    fence_height_m: float,
    required_height_m: float,
    mesh_aperture_mm: float,
    max_aperture_mm: float,
    buried_depth_m: float,
    gap_length_m: float,
    fence_length_m: float,
) -> dict[str, Any]:
    """Screen wildlife exclusion fencing at bridge approaches.

    Fencing fails at its weakest metre: one gap at a
    gate, shallow burial where animals dig, or mesh a
    juvenile squeezes through undoes kilometres of
    correct fence.
    """
    height = require_positive(fence_height_m, "fence_height_m", max_value=10.0)
    required = require_positive(required_height_m, "required_height_m", max_value=10.0)
    aperture = require_positive(mesh_aperture_mm, "mesh_aperture_mm", max_value=1_000.0)
    max_aperture = require_positive(max_aperture_mm, "max_aperture_mm", max_value=1_000.0)
    buried = require_finite_range(buried_depth_m, "buried_depth_m", 0.0, 5.0)
    gap = require_finite_range(gap_length_m, "gap_length_m", 0.0, 100_000.0)
    length = require_positive(fence_length_m, "fence_length_m", max_value=1_000_000.0)
    completeness = 1.0 - gap / length
    state = first_failure_state(
        (height < required, "fence_height_insufficient"),
        (aperture > max_aperture, "mesh_aperture_too_wide"),
        (buried < 0.3, "burial_depth_insufficient"),
        (completeness < 0.99, "fence_gaps_excessive"),
        ok_state="acceptable",
    )
    return state_result(state, completeness_share=round(completeness, 4))
