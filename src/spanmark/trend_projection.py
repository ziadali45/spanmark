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
