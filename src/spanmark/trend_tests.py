"""Statistical tests over reading series: shifts, breaks, drift.

The register machinery in ``spanmark.trends`` fits slopes and
projects crossings. These checks ask the sharper questions a
slope cannot: has the level stepped, has the trend broken, is
the drift cumulative? Each takes stated summary inputs and
names its verdict state.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_count,
    require_finite_range,
    require_positive,
    verdict_result,
)


def level_shift(
    *,
    baseline_mean: float,
    baseline_std: float,
    recent_mean: float,
    recent_readings: int,
) -> dict[str, Any]:
    """Whether recent readings have stepped away from the baseline.

    A slope fit smears a sudden step — a sensor swap, a
    bearing seating, a crack opening — across the whole
    series. Comparing the recent mean with the baseline in
    standard-error units names the step directly, and the
    reading count keeps two odd values from posing as one.
    """
    baseline = require_finite_range(baseline_mean, "baseline_mean", -1_000_000.0, 1_000_000.0)
    spread = require_positive(baseline_std, "baseline_std", max_value=1_000_000.0)
    recent = require_finite_range(recent_mean, "recent_mean", -1_000_000.0, 1_000_000.0)
    count = require_count(recent_readings, "recent_readings", max_count=100_000)
    shift = recent - baseline
    standard_error = spread / math.sqrt(count)
    z_score = shift / standard_error if standard_error else 0.0
    return verdict_result(
        (count < 3, "too_few_recent_readings"),
        (z_score >= 3.0, "level_shifted_up"),
        (z_score <= -3.0, "level_shifted_down"),
        (abs(z_score) >= 2.0, "level_shift_suspected"),
        ok_state="level_consistent_with_baseline",
        shift=round(shift, 4),
        shift_in_baseline_std=round(shift / spread, 3),
        z_score=round(z_score, 3),
        recent_readings=count,
    )


def forecast_interval(
    *,
    fitted_latest: float,
    slope_per_year: float,
    rmse: float,
    horizon_years: float,
    series_span_years: float,
    threshold: float,
) -> dict[str, Any]:
    """Projected value with its widening uncertainty band.

    A trend line projected a decade past a two-year series
    is a guess wearing a ruler. The prediction band widens
    with the square root of how far beyond the observed
    span the projection reaches, so the same slope earns a
    narrow band inside the data and an honest one outside
    it. Whether the band, not just the line, crosses the
    threshold is the planning question: a line below the
    threshold whose band is above it is not reassurance.
    """
    fitted = require_finite_range(fitted_latest, "fitted_latest", -1_000_000.0, 1_000_000.0)
    slope = require_finite_range(slope_per_year, "slope_per_year", -1_000_000.0, 1_000_000.0)
    residual = require_finite_range(rmse, "rmse", 0.0, 1_000_000.0)
    horizon = require_positive(horizon_years, "horizon_years", max_value=200.0)
    span = require_positive(series_span_years, "series_span_years", max_value=200.0)
    limit = require_finite_range(threshold, "threshold", -1_000_000.0, 1_000_000.0)
    projected = fitted + slope * horizon
    half_width = 1.96 * residual * math.sqrt(1.0 + horizon / span)
    upper = projected + half_width
    lower = projected - half_width
    rising = slope > 0.0
    return verdict_result(
        (rising and lower >= limit, "band_entirely_past_threshold"),
        (rising and upper >= limit, "band_reaches_threshold"),
        (not rising and upper <= limit, "band_entirely_past_threshold"),
        (not rising and lower <= limit, "band_reaches_threshold"),
        ok_state="band_clear_of_threshold",
        projected_value=round(projected, 4),
        interval_low=round(lower, 4),
        interval_high=round(upper, 4),
        half_width=round(half_width, 4),
        extrapolation_ratio=round(horizon / span, 3),
    )
