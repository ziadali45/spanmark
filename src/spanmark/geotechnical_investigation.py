"""Geotechnical investigation: boreholes and testing.

Ground investigation scope decides foundation
risk. Borehole spacing, depth, and test coverage
state design confidence.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def borehole_layout(
    *,
    structure_length_m: float,
    pier_count: int,
    borehole_depth_m: float,
    foundation_depth_m: float,
) -> dict[str, Any]:
    """Borehole count and depth adequacy for foundations.

    Each pier needs ground data below foundation
    level; shallow holes miss bearing strata.
    """
    require_positive_fields(
        structure_length_m=structure_length_m,
        borehole_depth_m=borehole_depth_m,
        foundation_depth_m=foundation_depth_m,
    )
    require_positive_fields(pier_count=float(pier_count))
    boreholes_required = pier_count + 2
    depth_margin = borehole_depth_m - foundation_depth_m
    if depth_margin < 5.0:
        state = "boreholes_too_shallow_deepen"
    elif structure_length_m / boreholes_required > 100.0:
        state = "borehole_spacing_wide_add_holes"
    else:
        state = "investigation_layout_adequate"
    return {
        "state": state,
        "boreholes_required": boreholes_required,
        "depth_margin_m": round(depth_margin, 4),
    }


def characteristic_value(
    *,
    test_results: list[float],
    cautious_factor: float = 0.9,
) -> dict[str, Any]:
    """Cautious characteristic ground parameter value.

    Mean reduced by variability states the design
    value; few tests demand more caution.
    """
    from spanmark.errors import ValidationError

    if not test_results:
        raise ValidationError("at least one result is required")
    require_positive_fields(cautious_factor=cautious_factor)
    require_nonnegative_fields(minimum=min(test_results))
    mean_value = sum(test_results) / len(test_results)
    variance = sum((value - mean_value) ** 2 for value in test_results) / len(test_results)
    standard_deviation = variance**0.5
    characteristic = (mean_value - standard_deviation) * cautious_factor
    coefficient = standard_deviation / mean_value if mean_value else 0.0
    return {
        "state": "characteristic_value_derived",
        "mean_value": round(mean_value, 4),
        "characteristic_value": round(characteristic, 4),
        "coefficient_of_variation": round(coefficient, 4),
        "test_count": len(test_results),
    }
