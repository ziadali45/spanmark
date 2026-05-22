"""Trend forecasts: condition trajectories with uncertainty.

Inspection scores over years extrapolate to
intervention dates. Least-squares trend with
residual spread states crossing year and its
honest uncertainty band.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def linear_trend_crossing(
    *,
    years: list[float],
    scores: list[float],
    threshold_score: float,
) -> dict[str, Any]:
    """Year a declining score trend crosses a threshold.

    Slope from least squares; residual deviation sets
    the band. Flat or rising trends never cross and
    say so instead of extrapolating nonsense.
    """
    if len(years) != len(scores) or len(years) < 3:
        raise ValidationError("paired years and scores, at least three")
    count = len(years)
    mean_year = sum(years) / count
    mean_score = sum(scores) / count
    denominator = sum((year - mean_year) ** 2 for year in years)
    if denominator == 0.0:
        raise ValidationError("years must vary")
    paired = zip(years, scores, strict=True)
    slope = sum((year - mean_year) * (score - mean_score) for year, score in paired) / denominator
    intercept = mean_score - slope * mean_year
    residuals = [
        score - (intercept + slope * year) for year, score in zip(years, scores, strict=True)
    ]
    residual_deviation = math.sqrt(sum(value**2 for value in residuals) / count)
    if slope >= 0.0:
        return {
            "state": "trend_not_declining",
            "slope_per_year": round(slope, 6),
            "crossing_year": None,
        }
    crossing = (threshold_score - intercept) / slope
    band_years = residual_deviation / abs(slope) if slope else 0.0
    return {
        "state": "crossing_projected",
        "slope_per_year": round(slope, 6),
        "crossing_year": round(crossing, 4),
        "uncertainty_band_years": round(band_years, 4),
        "residual_deviation": round(residual_deviation, 4),
    }
