"""Visual impact: viewpoint assessment and photomontage.

New bridges change views for generations.
Magnitude, sensitivity, and distance state visual
significance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def visual_significance(
    *,
    magnitude_score: float,
    receptor_sensitivity: float,
    distance_m: float,
) -> dict[str, Any]:
    """Visual effect significance at a viewpoint.

    Magnitude decays with distance; sensitivity of
    receptors states overall significance.
    """
    for value in (magnitude_score, receptor_sensitivity):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("scores must be in [0, 1]")
    require_positive_fields(distance_m=distance_m)
    distance_factor = 1.0 / (1.0 + distance_m / 500.0)
    significance = magnitude_score * receptor_sensitivity * distance_factor
    if significance > 0.5:
        state = "visual_effect_major_significant"
    elif significance > 0.25:
        state = "visual_effect_moderate"
    else:
        state = "visual_effect_minor"
    return {
        "state": state,
        "significance_score": round(significance, 4),
        "distance_factor": round(distance_factor, 4),
    }


def structure_prominence(
    *,
    structure_height_m: float,
    viewpoint_distance_m: float,
    skyline_break_share: float = 0.0,
) -> dict[str, Any]:
    """Angular prominence of structure from viewpoint.

    Subtended angle states how dominant the bridge
    appears; skyline break adds landmark quality or
    intrusion.
    """
    require_positive_fields(
        structure_height_m=structure_height_m,
        viewpoint_distance_m=viewpoint_distance_m,
    )
    import math

    angle_degrees = math.degrees(math.atan(structure_height_m / viewpoint_distance_m))
    if angle_degrees > 10.0:
        state = "structure_dominant_in_view"
    elif angle_degrees > 3.0:
        state = "structure_prominent"
    else:
        state = "structure_subordinate_in_view"
    return {
        "state": state,
        "subtended_angle_degrees": round(angle_degrees, 4),
        "skyline_break_share": skyline_break_share,
    }
