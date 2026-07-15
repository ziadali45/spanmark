"""Benchmarking: unit costs and performance comparison.

Authorities compare bridge costs and condition to
peers. Percentile position states relative
performance.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def percentile_position(
    *,
    value: float,
    peer_values: list[float],
    lower_is_better: bool = True,
) -> dict[str, Any]:
    """Percentile rank of a value among peers.

    Rank among peer authorities states whether cost
    or condition is leading or lagging.
    """
    if not peer_values:
        raise ValidationError("at least one peer value is required")
    require_positive_fields(value=value)
    if lower_is_better:
        better_count = sum(1 for peer in peer_values if peer > value)
    else:
        better_count = sum(1 for peer in peer_values if peer < value)
    percentile = better_count / len(peer_values) * 100.0
    if percentile >= 75.0:
        state = "top_quartile_performance"
    elif percentile >= 50.0:
        state = "above_median_performance"
    elif percentile >= 25.0:
        state = "below_median_performance"
    else:
        state = "bottom_quartile_improve"
    return {
        "state": state,
        "percentile": round(percentile, 4),
        "peer_count": len(peer_values),
    }


def unit_cost_comparison(
    *,
    project_cost: float,
    deck_area_m2: float,
    benchmark_cost_per_m2: float,
) -> dict[str, Any]:
    """Project unit cost against benchmark rate.

    Cost per deck area against peer benchmark states
    estimating realism.
    """
    require_positive_fields(
        project_cost=project_cost,
        deck_area_m2=deck_area_m2,
        benchmark_cost_per_m2=benchmark_cost_per_m2,
    )
    unit_cost = project_cost / deck_area_m2
    variance_share = unit_cost / benchmark_cost_per_m2 - 1.0
    if variance_share > 0.3:
        state = "unit_cost_well_above_benchmark_explain"
    elif variance_share > 0.1:
        state = "unit_cost_above_benchmark"
    elif variance_share < -0.2:
        state = "unit_cost_well_below_benchmark_check_scope"
    else:
        state = "unit_cost_in_line_with_benchmark"
    return {
        "state": state,
        "unit_cost_per_m2": round(unit_cost, 4),
        "variance_share": round(variance_share, 4),
    }
