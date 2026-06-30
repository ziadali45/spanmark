"""Landscape design: planting, screening, and integration.

Bridges sit in landscapes for a century. Planting
survival, screening growth, and visual integration
state design maturity.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def planting_survival(
    *,
    trees_planted: int,
    survival_share: float,
    replacement_years: int = 5,
) -> dict[str, Any]:
    """Expected surviving trees with replacement planting.

    Establishment failures replaced during defects
    period state final canopy count.
    """
    require_positive_fields(trees_planted=float(trees_planted))
    if not 0.0 <= survival_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("survival share must be in [0, 1]")
    require_nonnegative_fields(replacement_years=float(replacement_years))
    survivors = trees_planted * survival_share
    failures = trees_planted - survivors
    replacements = failures if replacement_years > 0 else 0.0
    final_count = survivors + replacements * survival_share
    if survival_share < 0.7:
        state = "survival_poor_improve_stock_and_aftercare"
    elif survival_share < 0.85:
        state = "survival_moderate"
    else:
        state = "survival_good"
    return {
        "state": state,
        "expected_survivors": round(survivors, 4),
        "final_tree_count": round(final_count, 4),
    }


def screening_growth(
    *,
    initial_height_m: float,
    growth_rate_m_per_year: float,
    target_height_m: float,
) -> dict[str, Any]:
    """Years for screening planting to reach target height.

    Growth rate states when visual screening becomes
    effective against the structure.
    """
    require_positive_fields(
        initial_height_m=initial_height_m,
        growth_rate_m_per_year=growth_rate_m_per_year,
        target_height_m=target_height_m,
    )
    years_needed = max((target_height_m - initial_height_m) / growth_rate_m_per_year, 0.0)
    if years_needed > 15.0:
        state = "screening_slow_plant_larger_stock"
    elif years_needed > 7.0:
        state = "screening_medium_term"
    else:
        state = "screening_effective_soon"
    return {
        "state": state,
        "years_to_target": round(years_needed, 4),
    }
