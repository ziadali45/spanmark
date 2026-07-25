"""Diagnostics over reading series: season, outliers, reliability.

A fitted slope is only as honest as the series behind it.
These checks interrogate the series itself — seasonal swing
masquerading as trend, one reading steering the fit,
measurement noise swamping real change — before anyone
plans around the projection.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_above,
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


def measurement_reliability(
    *,
    true_variance: float,
    error_variance: float,
    readings_per_visit: int,
    visits: int,
) -> dict[str, Any]:
    """How much of the observed spread is real.

    Noisy readings attenuate every trend fitted through
    them: reliability is true variance over total, and
    averaging readings per visit buys it back. Below
    half, the series is mostly instrument and slopes
    fitted to it understate deterioration by design.
    """
    true_var = require_finite_range(true_variance, "true_variance", 0.0, 1e12)
    error_var = require_finite_range(error_variance, "error_variance", 0.0, 1e12)
    readings = require_count(readings_per_visit, "readings_per_visit", max_count=10_000)
    visit_count = require_count(visits, "visits", max_count=10_000_000)
    averaged_error = error_var / readings
    reliability = true_var / (true_var + averaged_error) if true_var + averaged_error else 0.0
    return verdict_result(
        (visit_count < 4, "too_few_visits_to_estimate_reliability"),
        (reliability < 0.5, "series_mostly_measurement_noise"),
        (reliability < 0.8, "trends_attenuated_by_measurement_error"),
        ok_state="measurement_reliability_adequate",
        reliability_share=round(reliability, 4),
        attenuation_factor=round(math.sqrt(reliability), 4),
        averaged_error_variance=round(averaged_error, 4),
    )


def autocorrelation_effective_sample(
    *,
    observations: int,
    lag1_correlation: float,
    slope_std_error: float,
) -> dict[str, Any]:
    """Effective sample size when readings remember yesterday.

    Serially correlated readings carry less information
    than their count claims: at lag-one correlation of
    a half, a hundred readings argue like thirty-three.
    Standard errors fitted as if independent understate
    uncertainty by the square root of that ratio.
    """
    count = require_sample_count(observations, "observations")
    correlation = require_finite_range(lag1_correlation, "lag1_correlation", -0.99, 0.99)
    std_error = require_finite_range(slope_std_error, "slope_std_error", 0.0, 1_000_000.0)
    effective = count * (1.0 - correlation) / (1.0 + correlation)
    inflation = math.sqrt(count / effective) if effective else 0.0
    return verdict_result(
        (correlation >= 0.7, "readings_strongly_autocorrelated"),
        (effective < 10, "effective_sample_under_ten"),
        (inflation >= 1.5, "standard_errors_understated_by_half_again"),
        ok_state="autocorrelation_mild",
        effective_observations=round(effective, 2),
        std_error_inflation=round(inflation, 4),
        corrected_std_error=round(std_error * inflation, 4),
    )


def rank_correlation_strength(
    *,
    concordant_pairs: int,
    discordant_pairs: int,
) -> dict[str, Any]:
    """Kendall tau from concordant and discordant pairs.

    Rank correlation survives outliers that wreck
    Pearson on condition scores. Tau states the excess
    of agreeing pairs, and the pair count states whether
    the association is measured or anecdotal.
    """
    concordant = require_count(
        concordant_pairs, "concordant_pairs", max_count=10_000_000, min_count=0
    )
    discordant = require_count(
        discordant_pairs, "discordant_pairs", max_count=10_000_000, min_count=0
    )
    total = concordant + discordant
    require_above(total, "total pairs", 0, "zero")
    tau = (concordant - discordant) / total
    return verdict_result(
        (total < 45, "too_few_pairs_to_judge_association"),
        (abs(tau) < 0.1, "rank_association_negligible"),
        (abs(tau) >= 0.7, "rank_association_strong"),
        (abs(tau) >= 0.4, "rank_association_moderate"),
        ok_state="rank_association_weak",
        kendall_tau=round(tau, 4),
        concordant_share=round(concordant / total, 4),
    )
