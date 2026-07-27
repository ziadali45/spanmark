"""Projection checks: persistence, decay, and forecastability.

Before a fitted trend is projected, these checks ask how
the series itself behaves forward — whether shocks persist
or decay, how stale a smoothed signal is, and whether the
series carries enough structure to forecast at all.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_below,
    require_count,
    require_finite_range,
    require_nonnegative,
    require_population,
    require_positive,
    require_share,
    verdict_result,
)


def persistence_forecast(
    *,
    current_value: float,
    long_run_mean: float,
    persistence_share: float,
    steps: int,
) -> dict[str, Any]:
    """Mean-reverting forecast from persistence.

    Values far from their long-run mean decay
    back at the persistence rate. Forecast and
    remaining gap state the expected path.
    """
    current = require_finite_range(current_value, "current_value", -1e12, 1e12)
    mean = require_finite_range(long_run_mean, "long_run_mean", -1e12, 1e12)
    persistence = require_share(persistence_share, "persistence_share")
    horizon = require_count(steps, "steps", max_count=10_000)
    forecast = mean + (current - mean) * persistence**horizon
    return verdict_result(
        (persistence >= 0.95, "near_unit_root_persistence"),
        (abs(forecast - mean) >= abs(current - mean) * 0.9, "gap_barely_closes"),
        ok_state="mean_reversion_expected",
        forecast_value=round(forecast, 4),
        remaining_gap=round(forecast - mean, 4),
    )


def half_life_check(
    *,
    persistence_share: float,
    decision_horizon_steps: int,
) -> dict[str, Any]:
    """Shock half-life against decision horizon.

    Shocks outliving the decision horizon must
    be planned around, not waited out. Half-life
    in steps states which.
    """
    persistence = require_positive(persistence_share, "persistence_share", max_value=1.0)
    require_below(persistence, "persistence_share", 1.0, "one")
    horizon = require_count(decision_horizon_steps, "decision_horizon_steps", max_count=100_000)
    half_life = math.log(0.5) / math.log(persistence)
    return verdict_result(
        (half_life > horizon, "shock_outlives_decision_horizon"),
        (half_life < 1.0, "shock_dissipates_immediately"),
        ok_state="shock_decays_within_horizon",
        half_life_steps=round(half_life, 4),
    )


def moving_average_lag(
    *,
    window_periods: int,
    trend_per_period: float,
) -> dict[str, Any]:
    """Lag bias of a moving average in a trend.

    A trailing average trails a rising series
    by half its window. Lag periods and bias
    state how stale the signal is.
    """
    window = require_count(window_periods, "window_periods", max_count=10_000)
    trend = require_finite_range(trend_per_period, "trend_per_period", -1e9, 1e9)
    lag = (window - 1) / 2.0
    return verdict_result(
        (window >= 24, "long_window_heavy_lag"),
        (window >= 12, "window_lags_a_year_of_months"),
        ok_state="lag_modest",
        lag_periods=lag,
        lag_bias=round(lag * trend, 4),
    )


def exponential_smoothing_weight(
    *,
    smoothing_share: float,
    periods_back: int,
) -> dict[str, Any]:
    """Weight left on an old observation.

    Exponential smoothing forgets geometrically.
    Remaining weight states how much history
    still speaks in the forecast.
    """
    alpha = require_share(smoothing_share, "smoothing_share")
    periods = require_count(periods_back, "periods_back", max_count=10_000, min_count=0)
    weight = alpha * (1.0 - alpha) ** periods
    return verdict_result(
        (alpha >= 0.8, "smoothing_chases_noise"),
        (alpha <= 0.05, "smoothing_barely_reacts"),
        ok_state="smoothing_balanced",
        remaining_weight=round(weight, 6),
        effective_memory_periods=round(1.0 / alpha, 4) if alpha else None,
    )


def _variance_strength(component: float, residual: float, field: str) -> float:
    """Component share of component plus residual variance."""
    checked = require_nonnegative(component, field, max_value=1e15)
    noise = require_positive(residual, "residual_variance", max_value=1e15)
    return checked / (checked + noise)


def seasonal_strength(
    *,
    seasonal_variance: float,
    residual_variance: float,
) -> dict[str, Any]:
    """Seasonal variance against residual noise.

    Strong seasonality justifies seasonal
    adjustment; weak seasonality makes it
    noise-fitting. Strength states which.
    """
    strength = _variance_strength(seasonal_variance, residual_variance, "seasonal_variance")
    return verdict_result(
        (strength >= 0.7, "seasonality_dominates"),
        (strength < 0.2, "seasonality_weak"),
        ok_state="seasonality_moderate",
        seasonal_strength=round(strength, 4),
    )


def trend_strength(
    *,
    trend_variance: float,
    residual_variance: float,
) -> dict[str, Any]:
    """Trend variance against residual noise.

    A trend buried in noise cannot be
    extrapolated honestly. Strength states
    whether direction is real.
    """
    strength = _variance_strength(trend_variance, residual_variance, "trend_variance")
    return verdict_result(
        (strength >= 0.7, "trend_dominates_series"),
        (strength < 0.2, "trend_buried_in_noise"),
        ok_state="trend_moderate",
        trend_strength=round(strength, 4),
    )


def forecastability_entropy(
    *,
    spectral_entropy_share: float,
) -> dict[str, Any]:
    """Spectral entropy as forecastability.

    Entropy near one is white noise; no model
    forecasts it. Share states whether
    forecasting effort can pay.
    """
    entropy = require_share(spectral_entropy_share, "spectral_entropy_share")
    return verdict_result(
        (entropy >= 0.9, "series_near_white_noise"),
        (entropy >= 0.7, "series_weakly_forecastable"),
        ok_state="series_forecastable",
        forecastability=round(1.0 - entropy, 4),
    )


def intermittency_check(
    *,
    zero_periods: int,
    total_periods: int,
    average_demand: float,
) -> dict[str, Any]:
    """Intermittent demand zero share.

    Demand that is mostly zeros breaks normal
    forecasting. Zero share states the
    intermittency class.
    """
    zeros = require_count(zero_periods, "zero_periods", max_count=1_000_000, min_count=0)
    total = require_population(total_periods, "total_periods")
    require_below(zeros, "zero_periods", total, "total_periods", allow_equal=True)
    demand = require_nonnegative(average_demand, "average_demand", max_value=1e15)
    share = zeros / total
    return verdict_result(
        (share >= 0.7, "demand_highly_intermittent"),
        (share >= 0.4, "demand_intermittent"),
        ok_state="demand_regular",
        zero_share=round(share, 4),
        average_demand=demand,
    )
