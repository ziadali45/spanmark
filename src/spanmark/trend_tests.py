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
    require_int_range,
    require_nonnegative,
    require_positive,
    require_sample_count,
    require_share,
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


def trend_coverage(
    *,
    components_total: int,
    components_with_trend: int,
    median_readings_per_component: float,
    median_series_years: float,
    registers_covered_share: float,
) -> dict[str, Any]:
    """How much of the fleet trend forecasting can see.

    A crossing forecast is only as complete as the
    reading history behind it. Components with two
    readings cannot be fitted, registers whose readings
    began last year have no slope worth the name, and
    the fleet view silently becomes a view of the
    well-instrumented subset — usually the newest
    bridges, which needed the forecast least. Coverage
    states the fitted share, the typical series length
    in readings and years, and whether whole registers
    are dark, because a planning horizon built on a
    third of the fleet should be argued about as a
    third, not discovered as one when the unfitted
    components fail on their own schedule.
    """
    total = require_int_range(components_total, "components_total", 1, 10_000_000)
    fitted = require_int_range(components_with_trend, "components_with_trend", 0, 10_000_000)
    readings = require_finite_range(
        median_readings_per_component, "median_readings_per_component", 0.0, 100_000.0
    )
    years = require_finite_range(median_series_years, "median_series_years", 0.0, 200.0)
    registers = require_share(registers_covered_share, "registers_covered_share")
    fitted_share = fitted / total
    return verdict_result(
        (registers < 0.7, "whole_registers_dark_to_trends"),
        (fitted_share < 0.5, "minority_of_fleet_fitted"),
        (years < 2.0, "series_too_short_for_slopes"),
        (fitted_share >= 0.85, "trend_coverage_sound"),
        ok_state="trend_coverage_partial",
        fitted_share=round(fitted_share, 4),
        median_readings=readings,
        median_series_years=years,
        registers_covered_share=registers,
    )


def trend_agreement(
    *,
    components_fitted: int,
    components_worsening: int,
    components_improving: int,
    median_slope_per_year: float,
    slope_spread_per_year: float,
) -> dict[str, Any]:
    """Whether fitted trends tell one fleet story or many.

    A median slope near zero can mean a stable fleet
    or half the fleet collapsing while the other half
    recovers, and the two demand opposite programmes.
    The worsening and improving shares separate them,
    and the spread of slopes says whether the median
    represents anyone: a wide spread around a benign
    median is a fleet splitting into cohorts, usually
    by age or exposure, and the cohort split is the
    finding. Agreement in the worsening direction is
    the one case where a fleet-wide treatment programme
    is honestly justified by trends alone.
    """
    fitted = require_finite_range(float(components_fitted), "components_fitted", 1.0, 1_000_000.0)
    worsening = require_finite_range(
        float(components_worsening), "components_worsening", 0.0, 1_000_000.0
    )
    improving = require_finite_range(
        float(components_improving), "components_improving", 0.0, 1_000_000.0
    )
    median = require_finite_range(median_slope_per_year, "median_slope_per_year", -1_000.0, 1_000.0)
    spread = require_finite_range(slope_spread_per_year, "slope_spread_per_year", 0.0, 1_000.0)
    worsening_share = worsening / fitted
    improving_share = improving / fitted
    return verdict_result(
        (worsening_share >= 0.7, "fleet_worsening_together"),
        (
            worsening_share >= 0.3 and improving_share >= 0.3,
            "fleet_splitting_into_cohorts",
        ),
        (spread >= abs(median) * 4.0 and spread > 0, "median_represents_nobody"),
        (improving_share >= 0.6, "fleet_improving_together"),
        ok_state="fleet_mostly_stable",
        worsening_share=round(worsening_share, 4),
        improving_share=round(improving_share, 4),
        median_slope_per_year=median,
        slope_spread_per_year=spread,
    )


def trend_break_detection(
    *,
    observations: int,
    slope_before_per_year: float,
    slope_after_per_year: float,
    years_since_break: float,
    intervention_at_break_share: float,
) -> dict[str, Any]:
    """Whether a trend broke, and whether anything explains it.

    A slope change after an intervention is the
    intervention working or failing; the same break
    with no intervention is the asset changing
    behaviour, which demands a cause. Years since
    the break state whether the new slope is
    measured or extrapolated from two points.
    """
    count = require_finite_range(float(observations), "observations", 0.0, 10_000_000.0)
    before = require_finite_range(slope_before_per_year, "slope_before_per_year", -1_000.0, 1_000.0)
    after = require_finite_range(slope_after_per_year, "slope_after_per_year", -1_000.0, 1_000.0)
    years = require_finite_range(years_since_break, "years_since_break", 0.0, 1_000.0)
    intervention = require_share(intervention_at_break_share, "intervention_at_break_share")
    change = after - before
    reversed_sign = (before < 0 < after) or (after < 0 < before)
    return verdict_result(
        (count < 6, "too_few_observations_to_call_a_break"),
        (
            reversed_sign and intervention < 0.5,
            "trend_reversed_without_intervention_find_cause",
        ),
        (reversed_sign, "intervention_reversed_the_trend"),
        (abs(change) >= abs(before) and before != 0, "slope_doubled_after_break"),
        ok_state="no_material_trend_break",
        slope_change_per_year=round(change, 4),
        years_since_break=years,
        observations=int(count),
    )


def cusum_drift(
    *,
    baseline_mean: float,
    observed_mean: float,
    std_dev: float,
    observations: int,
    decision_interval: float,
) -> dict[str, Any]:
    """Cumulative drift from a baseline, in standard errors.

    Single readings scatter; a sustained shift accumulates.
    Dividing the mean shift by its standard error states
    how many sigmas of evidence the series carries, so a
    small shift seen many times outranks a large shift
    seen once — which is how bearings actually announce
    themselves.
    """
    baseline = require_finite_range(baseline_mean, "baseline_mean", -1_000_000.0, 1_000_000.0)
    observed = require_finite_range(observed_mean, "observed_mean", -1_000_000.0, 1_000_000.0)
    std = require_positive(std_dev, "std_dev", max_value=1_000_000.0)
    count = require_sample_count(observations, "observations")
    interval = require_positive(decision_interval, "decision_interval", max_value=100.0)
    shift = observed - baseline
    standard_error = std / math.sqrt(count)
    statistic = shift / standard_error
    return verdict_result(
        (count < 5, "too_few_observations_for_cusum"),
        (abs(statistic) >= interval, "sustained_drift_beyond_decision_interval"),
        (abs(statistic) >= interval / 2.0, "drift_accumulating_watch_closely"),
        ok_state="no_sustained_drift_from_baseline",
        mean_shift=round(shift, 4),
        standard_error=round(standard_error, 4),
        cusum_statistic=round(statistic, 4),
        observations=count,
    )


def changepoint_evidence(
    *,
    mean_before: float,
    mean_after: float,
    pooled_std: float,
    observations_before: int,
    observations_after: int,
) -> dict[str, Any]:
    """Evidence that a level actually shifted at a point.

    Before-and-after means differ by weather as often
    as by intervention. Effect size in pooled standard
    deviations and the t statistic against sample sizes
    state whether the shift is a finding or a story
    told around two noisy averages.
    """
    before = require_finite_range(mean_before, "mean_before", -1_000_000.0, 1_000_000.0)
    after = require_finite_range(mean_after, "mean_after", -1_000_000.0, 1_000_000.0)
    std = require_positive(pooled_std, "pooled_std", max_value=1_000_000.0)
    count_before = require_count(observations_before, "observations_before", max_count=10_000_000)
    count_after = require_count(observations_after, "observations_after", max_count=10_000_000)
    shift = after - before
    standard_error = std * math.sqrt(1.0 / count_before + 1.0 / count_after)
    statistic = shift / standard_error
    return verdict_result(
        (min(count_before, count_after) < 5, "too_few_observations_either_side"),
        (abs(statistic) >= 3.0, "level_shift_evidence_strong"),
        (abs(statistic) >= 2.0, "level_shift_evidence_moderate"),
        ok_state="no_convincing_level_shift",
        shift=round(shift, 4),
        effect_size_std=round(shift / std, 4),
        t_statistic=round(statistic, 4),
        standard_error=round(standard_error, 4),
    )


def variance_change_check(
    *,
    variance_before: float,
    variance_after: float,
    samples_each: int,
) -> dict[str, Any]:
    """Whether scatter changed, not just the mean.

    A repair programme can hold average condition while
    variance doubles, hiding a splitting fleet. The
    variance ratio against its sampling spread states
    whether the widening is real or noise.
    """
    before = require_positive(variance_before, "variance_before", max_value=1e12)
    after = require_positive(variance_after, "variance_after", max_value=1e12)
    samples = require_count(samples_each, "samples_each", max_count=10_000_000)
    ratio = after / before
    log_ratio = math.log(ratio)
    std_error = math.sqrt(4.0 / max(samples - 1, 1))
    z = log_ratio / std_error if std_error else 0.0
    return verdict_result(
        (samples < 20, "too_few_samples_to_judge_variance"),
        (abs(z) >= 2.58, "variance_change_clearly_real"),
        (abs(z) >= 1.96, "variance_change_likely_real"),
        ok_state="variance_change_within_noise",
        variance_ratio=round(ratio, 4),
        std_deviation_ratio=round(math.sqrt(ratio), 4),
        z_statistic=round(z, 3),
    )


def event_rate_change(
    *,
    events_before: int,
    exposure_before: float,
    events_after: int,
    exposure_after: float,
) -> dict[str, Any]:
    """Defect rate change with exposure priced in.

    More defects after doubling inspections is not
    deterioration. Rates per exposure and their ratio,
    with Poisson spread, state whether the underlying
    rate moved or only the looking did.
    """
    before_events = require_count(events_before, "events_before", max_count=10_000_000, min_count=0)
    after_events = require_count(events_after, "events_after", max_count=10_000_000, min_count=0)
    before_exposure = require_positive(exposure_before, "exposure_before", max_value=1e12)
    after_exposure = require_positive(exposure_after, "exposure_after", max_value=1e12)
    rate_before = before_events / before_exposure
    rate_after = after_events / after_exposure
    if before_events == 0 or after_events == 0:
        ratio = None
        z = 0.0
    else:
        ratio = rate_after / rate_before
        z = math.log(ratio) / math.sqrt(1.0 / before_events + 1.0 / after_events)
    return verdict_result(
        (before_events < 5 or after_events < 5, "too_few_events_to_judge_rate"),
        (abs(z) >= 2.58, "rate_change_clearly_real"),
        (abs(z) >= 1.96, "rate_change_likely_real"),
        ok_state="rate_change_within_poisson_noise",
        rate_before=round(rate_before, 4),
        rate_after=round(rate_after, 4),
        rate_ratio=round(ratio, 4) if ratio is not None else None,
        z_statistic=round(z, 3),
    )


def runs_randomness_check(
    *,
    runs: int,
    first_group: int,
    second_group: int,
) -> dict[str, Any]:
    """Whether a sequence alternates as chance expects.

    Too few runs means clustering: defects bunching by
    crew, season, or bridge. Expected runs and the
    z score state whether the bunching is structure
    or coincidence.
    """
    observed = require_count(runs, "runs", max_count=10_000_000)
    first = require_count(first_group, "first_group", max_count=10_000_000)
    second = require_count(second_group, "second_group", max_count=10_000_000)
    total = first + second
    expected = 2.0 * first * second / total + 1.0
    variance = (
        2.0 * first * second * (2.0 * first * second - total) / (total**2 * (total - 1.0))
        if total > 1
        else 0.0
    )
    z = (observed - expected) / math.sqrt(variance) if variance > 0 else 0.0
    return verdict_result(
        (total < 20, "sequence_too_short_to_judge_runs"),
        (z <= -2.58, "clustering_clearly_beyond_chance"),
        (z >= 2.58, "alternation_clearly_beyond_chance"),
        (abs(z) >= 1.96, "runs_pattern_likely_real"),
        ok_state="runs_consistent_with_chance",
        expected_runs=round(expected, 2),
        z_statistic=round(z, 3),
    )


def mann_whitney_check(
    *,
    u_statistic: float,
    first_group: int,
    second_group: int,
) -> dict[str, Any]:
    """Rank-sum difference between two groups.

    Condition distributions are skewed, so rank tests
    judge group differences without normality theatre.
    U against its chance mean and spread states
    whether one fleet really runs worse than another.
    """
    u_value = require_nonnegative(u_statistic, "u_statistic", max_value=1e12)
    first = require_count(first_group, "first_group", max_count=10_000_000)
    second = require_count(second_group, "second_group", max_count=10_000_000)
    mean_u = first * second / 2.0
    std_u = math.sqrt(first * second * (first + second + 1) / 12.0)
    z = (u_value - mean_u) / std_u if std_u else 0.0
    return verdict_result(
        (first < 8 or second < 8, "groups_too_small_for_rank_test"),
        (abs(z) >= 2.58, "group_difference_clearly_real"),
        (abs(z) >= 1.96, "group_difference_likely_real"),
        ok_state="group_difference_within_chance",
        expected_u=round(mean_u, 2),
        z_statistic=round(z, 3),
        probability_superiority=round(u_value / (first * second), 4),
    )
