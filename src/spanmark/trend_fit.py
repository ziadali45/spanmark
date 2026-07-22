"""Line fitting for reading series: least squares and residuals.

The register trend machinery in ``spanmark.trends`` fits each
component's readings with an ordinary least-squares line and
projects it to the alert threshold. The fit itself lives here
so the register code and the statistical checks in
``spanmark.trend_tests`` share one implementation.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import DAYS_PER_YEAR, median, parse_date, require_above, verdict_result

# A fit needs at least three readings spread over a month before a
# slope means anything; below that the trend is reported as such.
MIN_READINGS = 3
MIN_SPAN_DAYS = 30


def _residual_ss(points: list[tuple[float, float]], slope: float, intercept: float) -> float:
    """Squared distance from the fitted line, summed over the series."""
    return sum((y - (intercept + slope * x)) ** 2 for x, y in points)


def least_squares(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fit y = intercept + slope * x; return slope, intercept, rmse.

    The caller guarantees at least two distinct x values. RMSE is
    in y units, so a reader can judge the fit against the
    threshold distance without a statistics table.
    """
    count = len(points)
    mean_x = sum(x for x, _ in points) / count
    mean_y = sum(y for _, y in points) / count
    sxx = sum((x - mean_x) ** 2 for x, _ in points)
    require_above(sxx, "reading date spread", 0, "zero")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / sxx
    intercept = mean_y - slope * mean_x
    rmse = math.sqrt(_residual_ss(points, slope, intercept) / count)
    return slope, intercept, rmse


def fit_r_squared(points: list[tuple[float, float]], slope: float, intercept: float) -> float:
    """Share of variance the fitted line explains, 0 to 1.

    A flat series has no variance to explain; a line through it
    is a perfect description, so it reports 1 rather than
    dividing by zero. A noisy series reports low, warning the
    reader that the crossing date rests on a weak fit.
    """
    mean_y = sum(y for _, y in points) / len(points)
    total = sum((y - mean_y) ** 2 for _, y in points)
    if total == 0:
        return 1.0
    return max(0.0, 1.0 - _residual_ss(points, slope, intercept) / total)


def robust_trend(readings: list[tuple[str, float]]) -> dict[str, Any]:
    """Theil-Sen slope of a dated series, beside the OLS slope.

    One wild reading — a mis-keyed digit, a sensor swapped
    mid-series — drags a least-squares line toward itself.
    The median of every pairwise slope ignores it: half the
    pairs must move before the estimate does. Reporting both
    slopes turns their disagreement into a data-quality
    signal instead of a silent choice between them.
    """
    if len(readings) < MIN_READINGS:
        raise ValidationError(f"robust trend needs at least {MIN_READINGS} readings")
    dated = sorted((parse_date(day, "measured_on"), float(value)) for day, value in readings)
    origin = dated[0][0]
    points = [(float((day - origin).days), value) for day, value in dated]
    if points[-1][0] < MIN_SPAN_DAYS:
        raise ValidationError(f"robust trend needs a span of at least {MIN_SPAN_DAYS} days")
    pairs = [
        (before, after)
        for index, before in enumerate(points)
        for after in points[index + 1 :]
        if after[0] != before[0]
    ]
    pairwise_slopes = [(after[1] - before[1]) / (after[0] - before[0]) for before, after in pairs]
    rising = sum(1 for before, after in pairs if after[1] > before[1])
    falling = sum(1 for before, after in pairs if after[1] < before[1])
    require_above(len(pairwise_slopes), "pairwise slopes", 0, "zero")
    sen_slope = median(pairwise_slopes)
    sen_intercept = median([value - sen_slope * day for day, value in points])
    ols_slope, _, _ = least_squares(points)
    directed = rising + falling
    outlier = abs(sen_slope - ols_slope) > abs(sen_slope) * 0.5 and sen_slope != 0.0
    return verdict_result(
        (outlier, "outlier_distorts_least_squares"),
        ok_state="slopes_agree",
        readings=len(points),
        span_days=int(points[-1][0]),
        theil_sen_slope_per_year=round(sen_slope * DAYS_PER_YEAR, 4),
        least_squares_slope_per_year=round(ols_slope * DAYS_PER_YEAR, 4),
        fitted_latest=round(sen_intercept + sen_slope * points[-1][0], 4),
        rising_pair_share=round(rising / directed, 4) if directed else None,
        outlier_suspected=outlier,
    )
