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
    require_below,
    require_count,
    require_finite_range,
    require_population,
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


def spearman_significance(
    *,
    rho: float,
    samples: int,
) -> dict[str, Any]:
    """Whether a rank correlation clears chance.

    A rho from twelve bridges is a story; from a
    hundred it is evidence. The t statistic states
    which, at the sample size actually collected.
    """
    correlation = require_finite_range(rho, "rho", -0.999, 0.999)
    count = require_count(samples, "samples", max_count=10_000_000, min_count=3)
    t_statistic = correlation * math.sqrt((count - 2) / (1.0 - correlation**2))
    return verdict_result(
        (count < 20, "too_few_samples_to_judge_correlation"),
        (abs(t_statistic) >= 2.58, "correlation_clearly_beyond_chance"),
        (abs(t_statistic) >= 1.96, "correlation_likely_beyond_chance"),
        ok_state="correlation_within_chance",
        t_statistic=round(t_statistic, 3),
        variance_explained_share=round(correlation**2, 4),
    )


def seasonal_amplitude(
    *,
    peak_month_share: float,
    trough_month_share: float,
) -> dict[str, Any]:
    """Seasonal swing in defect discovery or workload.

    Work arriving three times faster in peak month
    than trough breaks flat staffing. Amplitude
    against the even-share baseline states how much
    seasonal flex the programme needs.
    """
    peak = require_share(peak_month_share, "peak_month_share")
    trough = require_share(trough_month_share, "trough_month_share")
    require_below(trough, "trough_month_share", peak, "peak_month_share", allow_equal=True)
    even = 1.0 / 12.0
    return verdict_result(
        (peak >= even * 2.0, "peak_month_double_even_share"),
        (trough > 0 and peak / trough >= 3.0, "peak_triple_trough"),
        (peak <= even * 1.2, "seasonality_weak"),
        ok_state="seasonality_moderate",
        peak_to_trough_ratio=round(peak / trough, 4) if trough else None,
        peak_index=round(peak / even, 4),
        trough_index=round(trough / even, 4),
    )


def error_decomposition(
    *,
    mean_squared_error: float,
    bias: float,
) -> dict[str, Any]:
    """Bias against variance inside forecast error.

    Squared error splits into systematic bias, which
    recalibration fixes, and variance, which only
    better information fixes. Shares state which
    investment the error actually calls for.
    """
    mse = require_positive(mean_squared_error, "mean_squared_error", max_value=1e18)
    mean_bias = require_finite_range(bias, "bias", -1e9, 1e9)
    bias_squared = mean_bias**2
    require_below(bias_squared, "bias squared", mse, "mean_squared_error", allow_equal=True)
    variance = mse - bias_squared
    return verdict_result(
        (bias_squared >= mse * 0.5, "error_mostly_bias_recalibrate"),
        (bias_squared <= mse * 0.1, "error_mostly_variance"),
        ok_state="error_mixed_bias_and_variance",
        bias_share=round(bias_squared / mse, 4),
        variance_share=round(variance / mse, 4),
        rmse=round(math.sqrt(mse), 4),
    )


def trend_significance(
    *,
    slope_per_year: float,
    slope_standard_error: float,
    years_observed: float,
) -> dict[str, Any]:
    """Slope against its standard error.

    A fitted deterioration slope smaller than its
    noise is a story, not a trend. The t-ratio and
    total change over the observed span state
    whether action can rest on the slope.
    """
    slope = require_finite_range(slope_per_year, "slope_per_year", -1e6, 1e6)
    error = require_positive(slope_standard_error, "slope_standard_error", max_value=1e6)
    years = require_positive(years_observed, "years_observed", max_value=1000.0)
    t_ratio = slope / error
    return verdict_result(
        (abs(t_ratio) < 1.0, "slope_within_noise"),
        (abs(t_ratio) < 2.0, "slope_marginally_significant"),
        ok_state="slope_significant",
        t_ratio=round(t_ratio, 4),
        total_change=round(slope * years, 4),
        change_uncertainty=round(error * years, 4),
    )


def level_shift_magnitude(
    *,
    before_mean: float,
    after_mean: float,
    pooled_std: float,
) -> dict[str, Any]:
    """Step change sized in pooled standard deviations.

    Means before and after an intervention differ
    by some amount; in noise units that amount
    states whether the step is a regime change
    or sampling weather.
    """
    before = require_finite_range(before_mean, "before_mean", -1e9, 1e9)
    after = require_finite_range(after_mean, "after_mean", -1e9, 1e9)
    std = require_positive(pooled_std, "pooled_std", max_value=1e9)
    effect = (after - before) / std
    return verdict_result(
        (abs(effect) >= 0.8, "large_level_shift"),
        (abs(effect) >= 0.5, "medium_level_shift"),
        (abs(effect) < 0.2, "shift_within_noise"),
        ok_state="small_level_shift",
        effect_size=round(effect, 4),
        raw_change=round(after - before, 4),
    )


def trend_break_test(
    *,
    slope_before: float,
    slope_after: float,
    difference_standard_error: float,
) -> dict[str, Any]:
    """Slope change across a suspected break date.

    Deterioration that steepens after an event
    is a different asset from one drifting
    steadily. Slope difference against its
    error states whether the break is real.
    """
    before = require_finite_range(slope_before, "slope_before", -1e6, 1e6)
    after = require_finite_range(slope_after, "slope_after", -1e6, 1e6)
    error = require_positive(difference_standard_error, "difference_standard_error", max_value=1e6)
    difference = after - before
    ratio = difference / error
    return verdict_result(
        (abs(ratio) >= 3.0, "trend_break_clear"),
        (abs(ratio) >= 2.0, "trend_break_likely"),
        ok_state="no_clear_trend_break",
        slope_difference=round(difference, 4),
        break_ratio=round(ratio, 4),
    )


def ewma_weight_check(
    *,
    smoothing_share: float,
    shift_size_std: float,
) -> dict[str, Any]:
    """EWMA smoothing against the shift it must catch.

    Heavy smoothing misses small sustained shifts;
    light smoothing cries wolf. Effective memory
    in samples states the trade the chosen
    weight has made.
    """
    smoothing = require_positive(smoothing_share, "smoothing_share", max_value=1.0)
    shift = require_positive(shift_size_std, "shift_size_std", max_value=100.0)
    memory = (2.0 - smoothing) / smoothing
    return verdict_result(
        (smoothing < 0.1 and shift >= 1.0, "smoothing_too_heavy_for_shift"),
        (smoothing > 0.5, "smoothing_light_noisy"),
        ok_state="ewma_weight_workable",
        effective_memory_samples=round(memory, 4),
        steady_state_std_factor=round(math.sqrt(smoothing / (2.0 - smoothing)), 4),
    )


def outlier_share_check(
    *,
    observations: int,
    outliers: int,
    expected_share: float,
) -> dict[str, Any]:
    """Outlier count against the expected share.

    More outliers than the distribution promises
    means the model, not the data, is wrong.
    Observed against expected states the excess.
    """
    count = require_sample_count(observations, "observations")
    flagged = require_count(outliers, "outliers", max_count=10_000_000, min_count=0)
    require_below(flagged, "outliers", count, "observations", allow_equal=True)
    expected = require_share(expected_share, "expected_share")
    observed = flagged / count
    return verdict_result(
        (observed >= expected * 3 and expected > 0, "outliers_triple_expected"),
        (observed >= expected * 2 and expected > 0, "outliers_double_expected"),
        ok_state="outlier_share_as_expected",
        observed_share=round(observed, 4),
        expected_outliers=round(count * expected, 2),
    )


def gap_impact(
    *,
    series_days: int,
    missing_days: int,
    longest_gap_days: int,
) -> dict[str, Any]:
    """Missing data share and longest gap in a series.

    Scattered missing days thin a series; one
    long gap breaks it. Share and longest gap
    state whether trend fitting is honest.
    """
    total = require_population(series_days, "series_days")
    missing = require_count(missing_days, "missing_days", max_count=1_000_000, min_count=0)
    require_below(missing, "missing_days", total, "series_days", allow_equal=True)
    longest = require_count(longest_gap_days, "longest_gap_days", max_count=1_000_000, min_count=0)
    require_below(longest, "longest_gap_days", missing, "missing_days", allow_equal=True)
    share = missing / total
    return verdict_result(
        (longest >= 90, "quarter_year_gap_breaks_series"),
        (share >= 0.25, "quarter_of_series_missing"),
        ok_state="gaps_tolerable",
        missing_share=round(share, 4),
        present_days=total - missing,
    )


def regime_duration(
    *,
    observations_in_regime: int,
    total_observations: int,
    switches: int,
) -> dict[str, Any]:
    """Regime persistence against switching frequency.

    Long regimes with rare switches are states;
    frequent switches are noise wearing labels.
    Mean duration states which.
    """
    in_regime = require_count(
        observations_in_regime, "observations_in_regime", max_count=10_000_000, min_count=0
    )
    total = require_count(total_observations, "total_observations", max_count=10_000_000)
    require_below(
        in_regime, "observations_in_regime", total, "total_observations", allow_equal=True
    )
    changes = require_count(switches, "switches", max_count=10_000_000, min_count=0)
    mean_duration = total / (changes + 1)
    return verdict_result(
        (mean_duration < 3.0, "regimes_too_short_to_name"),
        (in_regime / total >= 0.9, "single_regime_dominates"),
        ok_state="regimes_persistent",
        regime_share=round(in_regime / total, 4),
        mean_duration=round(mean_duration, 4),
    )


def volatility_clustering(
    *,
    high_volatility_periods: int,
    total_periods: int,
    adjacent_high_pairs: int,
) -> dict[str, Any]:
    """High-volatility periods clustering together.

    Volatility that clusters breaks independence
    assumptions in risk models. Adjacent pairs
    against chance states the clustering.
    """
    high = require_count(
        high_volatility_periods, "high_volatility_periods", max_count=1_000_000, min_count=0
    )
    total = require_population(total_periods, "total_periods")
    require_below(high, "high_volatility_periods", total, "total_periods", allow_equal=True)
    pairs = require_count(
        adjacent_high_pairs, "adjacent_high_pairs", max_count=1_000_000, min_count=0
    )
    share = high / total
    expected_pairs = (total - 1) * share * share
    return verdict_result(
        (expected_pairs > 0 and pairs >= expected_pairs * 2, "volatility_clusters_strongly"),
        (share >= 0.5, "half_of_periods_high_volatility"),
        ok_state="volatility_scattered",
        high_share=round(share, 4),
        expected_adjacent_pairs=round(expected_pairs, 4),
    )
