"""Steel fabrication: welds, tolerances, and trial erection.

Fabrication quality decides fit on site. Weld
volume, tolerance stack, and trial assembly state
erection risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def weld_volume(
    *,
    weld_length_m: float,
    leg_size_mm: float,
    weld_type: str = "fillet",
) -> dict[str, Any]:
    """Weld metal volume and deposition time.

    Fillet volume grows with leg size squared;
    deposition rate states fabrication hours.
    """
    require_positive_fields(weld_length_m=weld_length_m, leg_size_mm=leg_size_mm)
    if weld_type == "fillet":
        area_mm2 = leg_size_mm**2 / 2.0
    elif weld_type == "butt":
        area_mm2 = leg_size_mm**2 * 0.8
    else:
        from spanmark.errors import ValidationError

        raise ValidationError(f"unknown weld type {weld_type}")
    volume_cm3 = area_mm2 * weld_length_m * 1000.0 / 1000.0
    mass_kg = volume_cm3 * 7.85 / 1000.0
    deposition_hours = mass_kg / 2.0
    return {
        "state": "weld_quantified",
        "weld_mass_kg": round(mass_kg, 4),
        "deposition_hours": round(deposition_hours, 4),
    }


def tolerance_stack(
    *,
    segment_tolerances_mm: list[float],
    allowable_total_mm: float,
) -> dict[str, Any]:
    """Accumulated fabrication tolerance over segments.

    Root-sum-square stack states probable fit;
    worst-case sum states guaranteed fit.
    """
    require_positive_fields(allowable_total_mm=allowable_total_mm)
    from spanmark.errors import ValidationError

    if not segment_tolerances_mm:
        raise ValidationError("at least one segment is required")
    require_nonnegative_fields(minimum=min(segment_tolerances_mm))
    worst_case = sum(segment_tolerances_mm)
    rss = sum(tolerance**2 for tolerance in segment_tolerances_mm) ** 0.5
    if worst_case <= allowable_total_mm:
        state = "tolerance_guaranteed_fit"
    elif rss <= allowable_total_mm:
        state = "tolerance_probable_fit_trial_erect"
    else:
        state = "tolerance_stack_exceeds_allowance"
    return {
        "state": state,
        "worst_case_mm": round(worst_case, 4),
        "rss_mm": round(rss, 4),
    }
