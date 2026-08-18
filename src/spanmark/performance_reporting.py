"""Performance reporting: KPIs and trend direction.

Boards track bridge performance through indicators.
Target achievement and trend state management
attention.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def kpi_assessment(
    *,
    actual: float,
    target: float,
    higher_is_better: bool = True,
    tolerance_share: float = 0.05,
) -> dict[str, Any]:
    """KPI achievement against target with tolerance.

    Variance beyond tolerance states red rating;
    direction states improvement need.
    """
    require_positive_fields(target=target)
    variance_share = actual / target - 1.0 if higher_is_better else 1.0 - actual / target
    if variance_share >= 0.0:
        rating = "green_on_target"
    elif variance_share >= -tolerance_share:
        rating = "amber_within_tolerance"
    else:
        rating = "red_below_target"
    return {
        "state": rating,
        "variance_share": round(variance_share, 4),
    }


def trend_direction(
    *,
    values: list[float],
) -> dict[str, Any]:
    """Trend direction from a KPI time series.

    Slope over periods states improving, stable, or
    deteriorating performance.
    """
    if len(values) < 2:
        raise ValidationError("at least two values are required")
    periods = len(values)
    mean_x = (periods - 1) / 2.0
    mean_y = sum(values) / periods
    numerator = sum((index - mean_x) * (value - mean_y) for index, value in enumerate(values))
    denominator = sum((index - mean_x) ** 2 for index in range(periods))
    slope = numerator / denominator if denominator else 0.0
    relative_slope = slope / mean_y if mean_y else 0.0
    if relative_slope > 0.02:
        state = "trend_improving"
    elif relative_slope < -0.02:
        state = "trend_deteriorating"
    else:
        state = "trend_stable"
    return {
        "state": state,
        "slope_per_period": round(slope, 4),
        "relative_slope": round(relative_slope, 4),
    }
