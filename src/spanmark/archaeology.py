"""Archaeology: watching briefs and finds risk.

Bridge foundations disturb buried heritage.
Trial trenching coverage and finds density state
mitigation cost.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def trial_trench_coverage(
    *,
    site_area_m2: float,
    trench_area_m2: float,
    target_coverage_share: float = 0.05,
) -> dict[str, Any]:
    """Trial trench sample coverage of a site.

    Five percent sample is standard evaluation;
    shortfall states consent risk.
    """
    require_positive_fields(site_area_m2=site_area_m2, trench_area_m2=trench_area_m2)
    require_positive_fields(target_coverage_share=target_coverage_share)
    coverage = trench_area_m2 / site_area_m2
    additional_needed = max(site_area_m2 * target_coverage_share - trench_area_m2, 0.0)
    if coverage >= target_coverage_share:
        state = "evaluation_coverage_adequate"
    else:
        state = "evaluation_coverage_short_add_trenches"
    return {
        "state": state,
        "coverage_share": round(coverage, 4),
        "additional_trench_area_m2": round(additional_needed, 4),
    }


def finds_processing_cost(
    *,
    finds_count: int,
    significant_share: float,
    cost_per_find: float = 50.0,
) -> dict[str, Any]:
    """Post-excavation finds processing cost.

    Significant finds need specialist analysis and
    archive; count and share state budget.
    """
    require_nonnegative_fields(finds_count=float(finds_count), significant_share=significant_share)
    require_positive_fields(cost_per_find=cost_per_find)
    significant = finds_count * significant_share
    total_cost = finds_count * cost_per_find + significant * cost_per_find * 4.0
    if total_cost > 100_000.0:
        state = "post_ex_cost_major"
    elif total_cost > 20_000.0:
        state = "post_ex_cost_material"
    else:
        state = "post_ex_cost_minor"
    return {
        "state": state,
        "significant_finds": round(significant, 4),
        "processing_cost": round(total_cost, 4),
    }
