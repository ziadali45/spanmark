"""Distribution analytics: shape, spread, and concentration.

These checks describe how values are spread — skew,
relative variability, inequality across bridges — and
whether a summary statistic is hiding the shape that
matters for planning.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    require_above,
    require_below,
    require_count,
    require_finite_range,
    require_nonnegative,
    require_population,
    require_positive,
    require_sample_count,
    require_share,
    verdict_result,
)


def base_rate_neglect(
    *,
    test_sensitivity_share: float,
    false_positive_share: float,
    prevalence_share: float,
) -> dict[str, Any]:
    """Posterior probability a flagged defect is real.

    Accurate tests on rare defects mostly flag
    false alarms. Bayes with the prevalence
    states the share of flags worth a crew visit.
    """
    sensitivity = require_share(test_sensitivity_share, "test_sensitivity_share")
    false_positive = require_share(false_positive_share, "false_positive_share")
    prevalence = require_share(prevalence_share, "prevalence_share")
    true_flags = sensitivity * prevalence
    false_flags = false_positive * (1.0 - prevalence)
    total = true_flags + false_flags
    require_above(total, "flag rate", 0.0, "zero")
    posterior = true_flags / total
    return verdict_result(
        (posterior < 0.5, "most_flags_false_alarms"),
        (posterior >= 0.9, "flags_nearly_always_real"),
        ok_state="flags_mostly_real",
        posterior_share=round(posterior, 4),
        false_alarm_share=round(1.0 - posterior, 4),
    )


def interquartile_check(
    *,
    first_quartile: float,
    median_value: float,
    third_quartile: float,
) -> dict[str, Any]:
    """Quartile ordering and skew of a distribution.

    Median position inside the interquartile
    range states skew without assuming a shape.
    Crossed quartiles betray broken aggregation.
    """
    first = require_finite_range(first_quartile, "first_quartile", -1e12, 1e12)
    middle = require_finite_range(median_value, "median_value", -1e12, 1e12)
    third = require_finite_range(third_quartile, "third_quartile", -1e12, 1e12)
    crossed = not (first <= middle <= third)
    width = third - first
    position = (middle - first) / width if width > 0 else None
    return verdict_result(
        (crossed, "quartiles_crossed"),
        (position is not None and position <= 0.25, "median_low_in_range_right_skew"),
        (position is not None and position >= 0.75, "median_high_in_range_left_skew"),
        ok_state="distribution_near_symmetric",
        interquartile_range=round(width, 4),
        median_position=round(position, 4) if position is not None else None,
    )


def entropy_check(
    *,
    categories: int,
    largest_share: float,
) -> dict[str, Any]:
    """Category concentration against uniform spread.

    Largest share against the uniform benchmark
    states whether a classification carries
    information or merely labels.
    """
    count = require_population(categories, "categories")
    largest = require_share(largest_share, "largest_share")
    uniform = 1.0 / count
    require_below(uniform, "uniform share", largest, "largest_share", allow_equal=True)
    return verdict_result(
        (largest >= 0.8, "one_category_dominates"),
        (largest >= uniform * 3, "concentration_triple_uniform"),
        ok_state="categories_spread",
        uniform_share=round(uniform, 4),
        concentration_multiple=round(largest / uniform, 4),
    )


def coefficient_of_variation(
    *,
    mean_value: float,
    std_value: float,
) -> dict[str, Any]:
    """Spread relative to the mean.

    Absolute spread misleads across scales;
    coefficient of variation states whether
    variability is large for the quantity.
    """
    mean = require_positive(mean_value, "mean_value", max_value=1e12)
    std = require_nonnegative(std_value, "std_value", max_value=1e12)
    coefficient = std / mean
    return verdict_result(
        (coefficient >= 1.0, "spread_exceeds_mean"),
        (coefficient >= 0.5, "relative_spread_high"),
        ok_state="relative_spread_moderate",
        coefficient=round(coefficient, 4),
    )


def trimmed_share_check(
    *,
    observations: int,
    trimmed: int,
    trim_share_each_tail: float,
) -> dict[str, Any]:
    """Trimmed observations against the stated trim.

    Trimming more than declared quietly edits
    the evidence. Actual against declared
    states whether the trim was honest.
    """
    count = require_sample_count(observations, "observations")
    removed = require_count(trimmed, "trimmed", max_count=10_000_000, min_count=0)
    require_below(removed, "trimmed", count, "observations", allow_equal=True)
    declared = require_share(trim_share_each_tail, "trim_share_each_tail")
    actual = removed / count
    expected = declared * 2.0
    return verdict_result(
        (actual > expected * 1.5 and expected > 0, "trimmed_far_more_than_declared"),
        (actual > expected and expected > 0, "trimmed_more_than_declared"),
        ok_state="trim_as_declared",
        actual_trim_share=round(actual, 4),
        expected_trim_share=round(expected, 4),
    )


def gini_concentration(
    *,
    gini_coefficient: float,
    participants: int,
) -> dict[str, Any]:
    """Inequality of shares across participants.

    Gini near one means one holder owns the
    programme. Coefficient against participant
    count states concentration honestly.
    """
    gini = require_share(gini_coefficient, "gini_coefficient")
    count = require_count(participants, "participants", max_count=10_000_000)
    return verdict_result(
        (gini >= 0.6, "shares_highly_unequal"),
        (gini >= 0.4, "shares_unequal"),
        ok_state="shares_reasonably_spread",
        gini_coefficient=gini,
        participants=count,
        equal_share=round(1.0 / count, 4),
    )


def top_decile_share(
    *,
    top_decile_value: float,
    total_value: float,
) -> dict[str, Any]:
    """Share held by the top tenth of bridges.

    Defect burden concentrated in a decile
    argues for targeted programmes. Share
    against the uniform tenth states it.
    """
    top = require_nonnegative(top_decile_value, "top_decile_value", max_value=1e15)
    total = require_positive(total_value, "total_value", max_value=1e15)
    require_below(top, "top_decile_value", total, "total_value", allow_equal=True)
    share = top / total
    return verdict_result(
        (share >= 0.5, "top_decile_holds_half"),
        (share >= 0.3, "top_decile_holds_third"),
        ok_state="burden_spread",
        top_decile_share=round(share, 4),
        multiple_of_uniform=round(share / 0.1, 4),
    )


def regression_dilution(
    *,
    measurement_error_variance: float,
    true_variance: float,
) -> dict[str, Any]:
    """Attenuation from measurement error.

    Noisy condition scores flatten every
    relationship estimated from them.
    Reliability ratio states the dilution.
    """
    error = require_nonnegative(
        measurement_error_variance, "measurement_error_variance", max_value=1e15
    )
    true = require_positive(true_variance, "true_variance", max_value=1e15)
    reliability = true / (true + error)
    return verdict_result(
        (reliability < 0.5, "measurement_error_dominates"),
        (reliability < 0.8, "estimates_materially_attenuated"),
        ok_state="measurement_reliable",
        reliability_ratio=round(reliability, 4),
        attenuation_share=round(1.0 - reliability, 4),
    )


def simpson_paradox_check(
    *,
    aggregate_rate_share: float,
    subgroup_rate_share: float,
) -> dict[str, Any]:
    """Aggregate rate against subgroup rate.

    Aggregates can reverse every subgroup
    trend when mix shifts. Gap states whether
    the headline rate can be trusted.
    """
    aggregate = require_share(aggregate_rate_share, "aggregate_rate_share")
    subgroup = require_share(subgroup_rate_share, "subgroup_rate_share")
    gap = aggregate - subgroup
    return verdict_result(
        (abs(gap) >= 0.2, "aggregate_far_from_subgroups"),
        (abs(gap) >= 0.1, "mix_effects_visible"),
        ok_state="aggregate_consistent",
        rate_gap=round(gap, 4),
    )


def outlier_leverage(
    *,
    leverage_share: float,
    predictors: int,
    observations: int,
) -> dict[str, Any]:
    """Leverage of one observation on a fit.

    High leverage points drag regressions.
    Leverage against the average states
    whether one bridge rules the model.
    """
    leverage = require_share(leverage_share, "leverage_share")
    terms = require_count(predictors, "predictors", max_count=10_000)
    count = require_sample_count(observations, "observations")
    average = (terms + 1) / count
    return verdict_result(
        (leverage >= 3.0 * average, "leverage_triple_average"),
        (leverage >= 2.0 * average, "leverage_double_average"),
        ok_state="leverage_ordinary",
        average_leverage=round(average, 6),
        leverage_multiple=round(leverage / average, 4),
    )


def cooks_distance_check(
    *,
    cooks_distance: float,
    observations: int,
) -> dict[str, Any]:
    """Cook's distance influence check.

    Distance above four over n marks an
    observation worth inspecting before
    trusting coefficients.
    """
    distance = require_nonnegative(cooks_distance, "cooks_distance", max_value=1e9)
    count = require_sample_count(observations, "observations")
    threshold = 4.0 / count
    return verdict_result(
        (distance >= 1.0, "observation_dominates_fit"),
        (distance > threshold, "observation_influential"),
        ok_state="observation_ordinary",
        threshold=round(threshold, 6),
    )
