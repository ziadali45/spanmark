"""Ground improvement: stone columns and surcharging.

Weak ground under approaches settles for years.
Stone columns and preloading state settlement
reduction and programme.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def stone_column_layout(
    *,
    treatment_area_m2: float,
    column_diameter_m: float = 0.8,
    spacing_m: float = 2.0,
) -> dict[str, Any]:
    """Stone column count and area replacement ratio.

    Replacement ratio states composite ground
    stiffness gain over untreated soil.
    """
    require_positive_fields(
        treatment_area_m2=treatment_area_m2,
        column_diameter_m=column_diameter_m,
        spacing_m=spacing_m,
    )
    column_area = math.pi * column_diameter_m**2 / 4.0
    cell_area = spacing_m**2
    replacement_ratio = column_area / cell_area
    column_count = int(treatment_area_m2 / cell_area) + 1
    if replacement_ratio > 0.25:
        state = "replacement_ratio_high"
    elif replacement_ratio > 0.12:
        state = "replacement_ratio_typical"
    else:
        state = "replacement_ratio_low_tighten_spacing"
    return {
        "state": state,
        "column_count": column_count,
        "area_replacement_ratio": round(replacement_ratio, 4),
    }


def surcharge_consolidation(
    *,
    clay_thickness_m: float,
    consolidation_coefficient_m2_per_year: float,
    target_consolidation_share: float = 0.9,
) -> dict[str, Any]:
    """Time to consolidate clay under surcharge preload.

    Drainage path and coefficient state months of
    preloading before approach construction.
    """
    require_positive_fields(
        clay_thickness_m=clay_thickness_m,
        consolidation_coefficient_m2_per_year=consolidation_coefficient_m2_per_year,
    )
    if not 0.0 < target_consolidation_share < 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("target share must be in (0, 1)")
    time_factor = 0.848 if target_consolidation_share >= 0.9 else 0.197
    drainage_path = clay_thickness_m / 2.0
    years = time_factor * drainage_path**2 / consolidation_coefficient_m2_per_year
    if years > 2.0:
        state = "consolidation_slow_vertical_drains_needed"
    elif years > 0.5:
        state = "consolidation_programme_material"
    else:
        state = "consolidation_quick"
    return {
        "state": state,
        "consolidation_years": round(years, 4),
        "consolidation_months": round(years * 12.0, 4),
    }
