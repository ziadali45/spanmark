"""Cable-stayed erection: stay installation and tuning.

Stays are installed and stressed in sequence.
Stay force adjustment and deck profile control
state erection accuracy.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def stay_force_adjustment(
    *,
    current_force_kn: float,
    target_force_kn: float,
    stay_area_mm2: float,
    stay_length_m: float,
    modulus_gpa: float = 195.0,
) -> dict[str, Any]:
    """Shim or jack adjustment to reach target stay force.

    Force change over stay stiffness states length
    adjustment at the anchorage.
    """
    require_positive_fields(
        current_force_kn=current_force_kn,
        target_force_kn=target_force_kn,
        stay_area_mm2=stay_area_mm2,
        stay_length_m=stay_length_m,
        modulus_gpa=modulus_gpa,
    )
    force_change_kn = target_force_kn - current_force_kn
    stiffness_kn_per_mm = modulus_gpa * stay_area_mm2 / (stay_length_m * 1000.0)
    adjustment_mm = force_change_kn / stiffness_kn_per_mm
    if abs(adjustment_mm) > 100.0:
        state = "adjustment_large_rejack_required"
    elif abs(adjustment_mm) > 20.0:
        state = "adjustment_shim_stack"
    else:
        state = "adjustment_fine_tuning"
    return {
        "state": state,
        "force_change_kn": round(force_change_kn, 4),
        "adjustment_mm": round(adjustment_mm, 4),
    }


def deck_profile_error(
    *,
    measured_levels_mm: list[float],
    design_levels_mm: list[float],
) -> dict[str, Any]:
    """Deck profile deviation from design geometry.

    Root-mean-square and maximum errors state
    geometry control during cantilever erection.
    """
    from spanmark.errors import ValidationError

    if not measured_levels_mm or len(measured_levels_mm) != len(design_levels_mm):
        raise ValidationError("level lists must match and be non-empty")
    errors = [
        measured - design
        for measured, design in zip(measured_levels_mm, design_levels_mm, strict=True)
    ]
    rms = (sum(error**2 for error in errors) / len(errors)) ** 0.5
    maximum = max(abs(error) for error in errors)
    require_nonnegative_fields(rms_mm=rms)
    if maximum > 50.0:
        state = "profile_error_large_correct_stays"
    elif maximum > 25.0:
        state = "profile_error_moderate"
    else:
        state = "profile_within_tolerance"
    return {
        "state": state,
        "rms_error_mm": round(rms, 4),
        "maximum_error_mm": round(maximum, 4),
    }
