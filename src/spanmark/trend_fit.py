"""Line fitting for reading series: least squares and residuals.

The register trend machinery in ``spanmark.trends`` fits each
component's readings with an ordinary least-squares line and
projects it to the alert threshold. The fit itself lives here
so the register code and the statistical checks in
``spanmark.trend_tests`` share one implementation.
"""

from __future__ import annotations

import math

from spanmark.validation import require_above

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
