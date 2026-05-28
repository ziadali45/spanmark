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
from spanmark.validation import require_positive_fields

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
    require_positive_fields(stress_range_mpa=stress_range_mpa)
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


def spectrum_damage(
    *,
    detail_type: str,
    stress_blocks: list[tuple[float, int]],
) -> dict[str, Any]:
    """Miner damage from a stress-range spectrum.

    Real traffic is a spectrum, not one stress range;
    damage sums each block's cycles over its S-N life.
    The heaviest vehicles usually dominate damage out
    of proportion to their count.
    """
    category = _DETAIL_CATEGORY_MPA.get(detail_type)
    if category is None:
        raise ValidationError(f"unknown detail type {detail_type}")
    if not stress_blocks:
        raise ValidationError("stress spectrum must not be empty")
    damage = 0.0
    dominant_share = 0.0
    for stress_range, cycles in stress_blocks:
        if stress_range <= 0.0 or cycles < 0:
            raise ValidationError("spectrum blocks need positive stress and cycles")
        block_life = 2_000_000.0 * (category / stress_range) ** 3
        block_damage = cycles / block_life
        damage += block_damage
        dominant_share = max(dominant_share, block_damage)
    if damage >= 1.0:
        state = "spectrum_damage_exhausts_detail"
    elif damage >= 0.5:
        state = "spectrum_damage_half_consumed"
    else:
        state = "spectrum_damage_tolerable"
    return {
        "state": state,
        "miner_damage": round(damage, 6),
        "dominant_block_share": round(dominant_share / damage, 4) if damage else 0.0,
        "remaining_life_share": round(max(1.0 - damage, 0.0), 4),
    }
