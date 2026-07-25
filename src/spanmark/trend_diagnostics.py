"""Diagnostics over reading series: season, outliers, reliability.

A fitted slope is only as honest as the series behind it.
These checks interrogate the series itself — seasonal swing
masquerading as trend, one reading steering the fit,
measurement noise swamping real change — before anyone
plans around the projection.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    require_count,
    require_finite_range,
    require_positive,
    require_sample_count,
    require_share,
    verdict_result,
)


def seasonal_adjustment_check(
    *,
    seasonal_amplitude: float,
    trend_slope_per_year: float,
    observations_per_year: int,
    years_observed: float,
    residual_std: float,
) -> dict[str, Any]:
    """Whether seasonality is hiding or faking the trend.

    Thermal movement breathes with the year; fitted raw,
    a series sampled mostly in summer invents a trend
    out of weather. Amplitude against residual spread
    states whether the seasonal term is real, and whole
    cycles observed state whether it can be separated
    from the slope at all.
    """
    amplitude = require_finite_range(seasonal_amplitude, "seasonal_amplitude", 0.0, 1_000_000.0)
    slope = require_finite_range(trend_slope_per_year, "trend_slope_per_year", -1_000.0, 1_000.0)
    per_year = require_count(observations_per_year, "observations_per_year", max_count=366)
    years = require_finite_range(years_observed, "years_observed", 0.0, 200.0)
    residual = require_positive(residual_std, "residual_std", max_value=1_000_000.0)
    cycles = years
    signal_ratio = amplitude / residual
    annual_swing = 2.0 * amplitude
    return verdict_result(
        (per_year < 4, "too_sparse_to_separate_season_from_trend"),
        (cycles < 2.0, "under_two_cycles_season_and_trend_confounded"),
        (signal_ratio >= 2.0 and abs(slope) < amplitude, "seasonal_swing_dwarfs_trend"),
        (signal_ratio >= 1.0, "seasonal_term_real_adjust_before_fitting"),
        ok_state="seasonality_small_against_residuals",
        signal_ratio=round(signal_ratio, 4),
        annual_swing=round(annual_swing, 4),
        cycles_observed=round(cycles, 2),
        observations_total=round(per_year * years, 2),
    )


def outlier_influence(
    *,
    observations: int,
    leverage_share: float,
    residual_std_multiple: float,
    slope_with_per_year: float,
    slope_without_per_year: float,
) -> dict[str, Any]:
    """Whether one reading is steering the whole trend.

    A point far from the rest in time has leverage; a
    point far from the line has residual; together they
    bend the slope. Cook-style distance combines both,
    and the slope with and without the point states the
    damage in units the planner actually uses.
    """
    count = require_sample_count(observations, "observations")
    leverage = require_share(leverage_share, "leverage_share")
    residual = require_finite_range(residual_std_multiple, "residual_std_multiple", 0.0, 100.0)
    with_point = require_finite_range(slope_with_per_year, "slope_with_per_year", -1_000.0, 1_000.0)
    without = require_finite_range(
        slope_without_per_year, "slope_without_per_year", -1_000.0, 1_000.0
    )
    if leverage >= 1.0:
        distance = float("inf")
    else:
        distance = (residual**2 / 2.0) * (leverage / (1.0 - leverage) ** 2)
    slope_change = with_point - without
    sign_flip = (with_point < 0 < without) or (without < 0 < with_point)
    return verdict_result(
        (count < 6, "too_few_observations_to_judge_influence"),
        (sign_flip, "one_reading_flips_the_trend_sign"),
        (distance >= 1.0, "influential_reading_investigate_before_fitting"),
        (distance >= 4.0 / count, "reading_worth_a_second_look"),
        ok_state="no_single_reading_steers_trend",
        cook_distance=round(distance, 4) if distance != float("inf") else None,
        slope_change_per_year=round(slope_change, 4),
        leverage_share=leverage,
    )
