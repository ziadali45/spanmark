"""Fatigue details: where cyclic load starts cracks.

Welded details concentrate stress; each detail
category carries an S-N curve of stress range
against cycles to failure. Assessment states
whether traffic spectra consume the detail inside
its design life.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError

_DETAIL_CATEGORY_MPA: dict[str, float] = {
    "plain_plate": 160.0,
    "transverse_weld": 80.0,
    "cope_hole": 63.0,
    "cover_plate_end": 50.0,
    "stud_shear_connector": 90.0,
}


def fatigue_life(
    *,
    detail_type: str,
    stress_range_mpa: float,
    cycles_per_year: int,
) -> dict[str, Any]:
    """Years to fatigue failure for a welded detail.

    Life follows the inverse cube of stress range
    from the category strength at two million cycles;
    halving stress range multiplies life eightfold,
    which is why detail improvement beats inspection.
    """
    category = _DETAIL_CATEGORY_MPA.get(detail_type)
    if category is None:
        raise ValidationError(f"unknown detail type {detail_type}")
    if stress_range_mpa <= 0.0:
        raise ValidationError("stress range must be positive")
    if cycles_per_year < 1:
        raise ValidationError("cycles per year must be at least one")
    cycles_to_failure = 2_000_000.0 * (category / stress_range_mpa) ** 3
    years = cycles_to_failure / cycles_per_year
    if years < 25.0:
        state = "fatigue_life_short_detail_improvement_needed"
    elif years < 75.0:
        state = "fatigue_life_within_design_horizon"
    else:
        state = "fatigue_life_ample"
    return {
        "state": state,
        "detail_category_mpa": category,
        "cycles_to_failure": round(cycles_to_failure),
        "years_to_failure": round(years, 4),
    }
