"""Accessibility design: gradients, widths, and rest landings.

Footbridges must serve wheelchairs, cycles, and
pushchairs. Gradient, clear width, and landing
spacing state inclusive design compliance.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def ramp_compliance(
    *,
    rise_m: float,
    ramp_length_m: float,
    clear_width_m: float,
    landing_count: int,
) -> dict[str, Any]:
    """Ramp gradient and landing compliance.

    Gradients steeper than one in twenty exclude
    independent wheelchair users; landings every
    ten metres allow rest.
    """
    require_positive_fields(rise_m=rise_m, ramp_length_m=ramp_length_m, clear_width_m=clear_width_m)
    if landing_count < 0:
        raise ValidationError("landing count must not be negative")
    gradient = rise_m / ramp_length_m
    landing_spacing = ramp_length_m / (landing_count + 1)
    issues = []
    if gradient > 0.05:
        issues.append("gradient_steeper_than_1_in_20")
    if clear_width_m < 1.8:
        issues.append("clear_width_below_1_8m")
    if landing_spacing > 10.0:
        issues.append("landing_spacing_over_10m")
    state = "ramp_non_compliant" if issues else "ramp_compliant"
    return {
        "state": state,
        "gradient_share": round(gradient, 4),
        "landing_spacing_m": round(landing_spacing, 4),
        "issues": issues,
    }


def tactile_paving_layout(
    *,
    crossing_width_m: float,
    approach_count: int,
    depth_m: float = 0.8,
) -> dict[str, Any]:
    """Tactile paving area at bridge approaches.

    Blister paving warns visually impaired users of
    crossings; area states material quantity.
    """
    require_positive_fields(crossing_width_m=crossing_width_m, depth_m=depth_m)
    if approach_count < 1:
        raise ValidationError("at least one approach is required")
    area = crossing_width_m * depth_m * approach_count
    return {
        "state": "tactile_layout_quantified",
        "tactile_area_m2": round(area, 4),
        "approaches": approach_count,
    }
