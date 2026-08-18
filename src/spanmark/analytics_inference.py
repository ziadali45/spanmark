"""Inference analytics: agreement, effect size, and odds.

These checks price the strength of evidence behind a
claim — whether inspectors agree beyond chance, whether
an intervention moved anything beyond noise, and whether
an association survives its own sample size.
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


def inter_rater_agreement(
    *,
    observed_agreement_share: float,
    chance_agreement_share: float,
    ratings: int,
) -> dict[str, Any]:
    """Inspector agreement beyond chance, as kappa.

    Two inspectors agreeing eighty-five percent sounds
    strong until chance agreement on mostly-sound
    elements is priced in. Kappa states the agreement
    that remains, and ratings count states whether it
    is measured or guessed.
    """
    observed = require_share(observed_agreement_share, "observed_agreement_share")
    chance = require_share(chance_agreement_share, "chance_agreement_share")
    count = require_count(ratings, "ratings", max_count=10_000_000)
    require_below(chance, "chance_agreement_share", 1.0, "one")
    kappa = (observed - chance) / (1.0 - chance)
    std_error = math.sqrt(observed * (1.0 - observed) / count) / (1.0 - chance)
    return verdict_result(
        (count < 30, "too_few_ratings_to_judge_agreement"),
        (kappa < 0.4, "inspector_agreement_weak_beyond_chance"),
        (kappa < 0.6, "inspector_agreement_moderate"),
        (kappa >= 0.8, "inspector_agreement_strong"),
        ok_state="inspector_agreement_substantial",
        kappa=round(kappa, 4),
        kappa_std_error=round(std_error, 4),
        disagreement_share=round(1.0 - observed, 4),
    )


def effect_size_estimate(
    *,
    mean_before: float,
    mean_after: float,
    pooled_std: float,
    samples_each: int,
) -> dict[str, Any]:
    """Standardised effect of an intervention, with spread.

    Raw condition-point gains cannot be compared across
    measures with different scatter. Cohen's d states
    the shift in standard deviations, and its standard
    error states whether the shift is measured or
    merely hoped.
    """
    before = require_finite_range(mean_before, "mean_before", -1e9, 1e9)
    after = require_finite_range(mean_after, "mean_after", -1e9, 1e9)
    std = require_positive(pooled_std, "pooled_std", max_value=1e9)
    samples = require_count(samples_each, "samples_each", max_count=10_000_000)
    effect = (after - before) / std
    std_error = math.sqrt(2.0 / samples + effect**2 / (4.0 * samples))
    return verdict_result(
        (samples < 20, "too_few_samples_to_judge_effect"),
        (abs(effect) < 0.2, "effect_small_in_standard_deviations"),
        (abs(effect) >= 0.8, "effect_large_in_standard_deviations"),
        (abs(effect) >= 0.5, "effect_medium_in_standard_deviations"),
        ok_state="effect_small_to_medium",
        cohens_d=round(effect, 4),
        effect_std_error=round(std_error, 4),
        raw_shift=round(after - before, 4),
    )


def multiple_comparison_threshold(
    *,
    tests_run: int,
    family_alpha_share: float,
) -> dict[str, Any]:
    """Per-test significance that keeps family error honest.

    Twenty pattern tests at five percent each give a
    sixty-four percent chance of one false alarm.
    Bonferroni and Sidak thresholds state the per-test
    bar that keeps the family rate where it was
    promised.
    """
    tests = require_count(tests_run, "tests_run", max_count=10_000_000)
    alpha = require_share(family_alpha_share, "family_alpha_share")
    bonferroni = alpha / tests
    sidak = 1.0 - (1.0 - alpha) ** (1.0 / tests)
    family_error = 1.0 - (1.0 - alpha) ** tests
    return verdict_result(
        (tests == 1, "single_test_no_correction_needed"),
        (family_error >= 0.5, "uncorrected_family_error_over_half"),
        (tests >= 20, "correction_material_at_this_test_count"),
        ok_state="correction_modest",
        bonferroni_alpha_share=round(bonferroni, 6),
        sidak_alpha_share=round(sidak, 6),
        uncorrected_family_error_share=round(family_error, 4),
    )


def odds_ratio_estimate(
    *,
    exposed_cases: int,
    exposed_total: int,
    unexposed_cases: int,
    unexposed_total: int,
) -> dict[str, Any]:
    """Odds of defect with an exposure against without.

    Deicing salt, heavy axle routes, marine spray:
    exposures are blamed by anecdote until the odds
    ratio states how much likelier defects are where
    the exposure is present, with its spread.
    """
    cases_e = require_count(exposed_cases, "exposed_cases", max_count=10_000_000, min_count=0)
    total_e = require_count(exposed_total, "exposed_total", max_count=10_000_000)
    cases_u = require_count(unexposed_cases, "unexposed_cases", max_count=10_000_000, min_count=0)
    total_u = require_count(unexposed_total, "unexposed_total", max_count=10_000_000)
    require_below(cases_e, "exposed_cases", total_e, "exposed_total", allow_equal=True)
    require_below(cases_u, "unexposed_cases", total_u, "unexposed_total", allow_equal=True)
    cells = (cases_e, total_e - cases_e, cases_u, total_u - cases_u)
    if min(cells) == 0:
        return verdict_result(
            ok_state="odds_ratio_undefined_with_empty_cell",
            odds_ratio=None,
            exposed_risk_share=round(cases_e / total_e, 4),
            unexposed_risk_share=round(cases_u / total_u, 4),
        )
    odds = (cases_e / (total_e - cases_e)) / (cases_u / (total_u - cases_u))
    std_error = math.sqrt(sum(1.0 / cell for cell in cells))
    return verdict_result(
        (min(cells) < 5, "cells_too_small_for_stable_odds"),
        (odds >= 3.0, "exposure_triples_defect_odds"),
        (odds >= 1.5, "exposure_raises_defect_odds"),
        (odds <= 0.67, "exposure_lowers_defect_odds"),
        ok_state="exposure_odds_near_neutral",
        odds_ratio=round(odds, 4),
        log_odds_std_error=round(std_error, 4),
        exposed_risk_share=round(cases_e / total_e, 4),
        unexposed_risk_share=round(cases_u / total_u, 4),
    )


def attributable_fraction(
    *,
    risk_exposed_share: float,
    risk_unexposed_share: float,
    exposure_prevalence_share: float,
) -> dict[str, Any]:
    """Share of defects the exposure accounts for.

    A strong odds ratio on a rare exposure explains
    few defects; a modest one on a common exposure
    explains many. Attributable fractions among the
    exposed and in the population state where removing
    the exposure would actually bite.
    """
    exposed = require_positive(risk_exposed_share, "risk_exposed_share", max_value=1.0)
    unexposed = require_share(risk_unexposed_share, "risk_unexposed_share")
    prevalence = require_share(exposure_prevalence_share, "exposure_prevalence_share")
    relative_risk = exposed / unexposed if unexposed else None
    among_exposed = (exposed - unexposed) / exposed
    population_risk = prevalence * exposed + (1.0 - prevalence) * unexposed
    population = (population_risk - unexposed) / population_risk if population_risk else 0.0
    return verdict_result(
        (among_exposed <= 0, "exposure_not_raising_risk"),
        (population >= 0.5, "exposure_accounts_for_half_of_defects"),
        (among_exposed >= 0.5, "half_of_exposed_defects_attributable"),
        ok_state="attributable_share_modest",
        relative_risk=round(relative_risk, 4) if relative_risk is not None else None,
        attributable_among_exposed_share=round(among_exposed, 4),
        attributable_population_share=round(population, 4),
    )


def market_concentration(
    *,
    largest_share: float,
    top_four_share: float,
    participants: int,
) -> dict[str, Any]:
    """How concentrated supply or defect ownership is.

    One contractor holding most of the programme is a
    resilience fact, not a procurement detail. Largest
    and top-four shares against participant count state
    whether alternatives genuinely exist.
    """
    largest = require_share(largest_share, "largest_share")
    top_four = require_share(top_four_share, "top_four_share")
    count = require_count(participants, "participants", max_count=10_000_000)
    require_below(largest, "largest_share", top_four, "top_four_share", allow_equal=True)
    return verdict_result(
        (largest >= 0.5, "single_participant_holds_half"),
        (top_four >= 0.8, "top_four_dominate"),
        (count < 4, "fewer_than_four_participants"),
        (top_four < 0.4, "supply_well_spread"),
        ok_state="concentration_moderate",
        largest_share=round(largest, 4),
        rest_share=round(1.0 - top_four, 4),
        effective_participants=round(1.0 / max(largest, 1e-9), 2),
    )


def percentile_rank(
    *,
    value: float,
    mean_value: float,
    std_value: float,
) -> dict[str, Any]:
    """Where one bridge sits in the fleet distribution.

    Raw condition scores invite league tables without
    spread. Z score and percentile state whether a
    bridge is ordinary, tail, or outlier worth its own
    investigation.
    """
    observed = require_finite_range(value, "value", -1e12, 1e12)
    mean = require_finite_range(mean_value, "mean_value", -1e12, 1e12)
    std = require_positive(std_value, "std_value", max_value=1e12)
    z = (observed - mean) / std
    percentile = 50.0 * (1.0 + math.erf(z / math.sqrt(2.0)))
    return verdict_result(
        (abs(z) >= 3.0, "outlier_beyond_three_sigma"),
        (abs(z) >= 2.0, "tail_of_distribution"),
        (abs(z) < 0.5, "near_fleet_average"),
        ok_state="within_normal_spread",
        z_score=round(z, 3),
        percentile=round(percentile, 2),
    )


def sampling_precision(
    *,
    proportion: float,
    sample_size: int,
) -> dict[str, Any]:
    """Margin around a sampled defect proportion.

    Inspecting a sample and quoting its rate as the
    network rate hides sampling noise. Standard error
    and the 95% margin state how far the true rate
    plausibly sits from the sampled one.
    """
    rate = require_share(proportion, "proportion")
    size = require_count(sample_size, "sample_size", max_count=10_000_000)
    standard_error = math.sqrt(rate * (1.0 - rate) / size)
    margin = 1.96 * standard_error
    return verdict_result(
        (margin >= 0.1, "sample_too_small_for_decision"),
        (margin >= 0.05, "sample_margin_wide"),
        ok_state="sample_precision_adequate",
        standard_error=round(standard_error, 4),
        margin_95=round(margin, 4),
        lower_bound=round(max(rate - margin, 0.0), 4),
        upper_bound=round(min(rate + margin, 1.0), 4),
    )


def multiple_comparisons(
    *,
    tests_run: int,
    alpha: float,
) -> dict[str, Any]:
    """False alarms expected from testing many bridges.

    Screening hundreds of elements at five percent
    significance manufactures false positives by
    arithmetic. Familywise error and the Bonferroni
    level state the correction the screen needs.
    """
    tests = require_population(tests_run, "tests_run")
    level = require_share(alpha, "alpha")
    familywise = 1.0 - (1.0 - level) ** tests
    return verdict_result(
        (familywise >= 0.9, "false_alarm_near_certain_uncorrected"),
        (familywise >= 0.5, "false_alarm_more_likely_than_not"),
        ok_state="familywise_error_contained",
        familywise_error_share=round(familywise, 4),
        expected_false_positives=round(tests * level, 4),
        bonferroni_alpha=round(level / tests, 6),
    )


def winsorised_mean_check(
    *,
    raw_mean: float,
    winsorised_mean: float,
    sample_std: float,
) -> dict[str, Any]:
    """Outlier pull on a mean, in standard deviations.

    A raw mean far from its winsorised twin is
    being dragged by extremes. The gap in noise
    units states whether reporting the raw mean
    misleads more than it informs.
    """
    raw = require_finite_range(raw_mean, "raw_mean", -1e9, 1e9)
    winsorised = require_finite_range(winsorised_mean, "winsorised_mean", -1e9, 1e9)
    std = require_positive(sample_std, "sample_std", max_value=1e9)
    pull = abs(raw - winsorised) / std
    return verdict_result(
        (pull >= 0.5, "outliers_drag_mean_heavily"),
        (pull >= 0.2, "outlier_pull_material"),
        ok_state="mean_robust_to_outliers",
        pull_in_std=round(pull, 4),
        raw_gap=round(raw - winsorised, 4),
    )


def missingness_bias(
    *,
    missing_share: float,
    observed_rate: float,
    missing_rate_assumed: float,
) -> dict[str, Any]:
    """True rate bounds under non-random missingness.

    Missing inspections are rarely missing at
    random. Blending the observed rate with an
    assumed rate for the missing states how far
    the headline could move.
    """
    missing = require_share(missing_share, "missing_share")
    observed = require_share(observed_rate, "observed_rate")
    assumed = require_share(missing_rate_assumed, "missing_rate_assumed")
    blended = (1.0 - missing) * observed + missing * assumed
    return verdict_result(
        (missing >= 0.3, "third_of_data_missing"),
        (abs(blended - observed) >= 0.05, "headline_moves_five_points"),
        ok_state="missingness_bias_small",
        blended_rate=round(blended, 4),
        headline_gap=round(blended - observed, 4),
    )


def calibration_slope(
    *,
    predicted_spread: float,
    observed_spread: float,
) -> dict[str, Any]:
    """Observed against predicted spread of outcomes.

    Forecasts whose predicted spread exceeds the
    observed are overconfident in reverse: too
    timid. Slope near one states the uncertainty
    claims match reality.
    """
    predicted = require_positive(predicted_spread, "predicted_spread", max_value=1e12)
    observed = require_nonnegative(observed_spread, "observed_spread", max_value=1e12)
    slope = observed / predicted
    return verdict_result(
        (slope >= 1.5, "outcomes_wider_than_predicted"),
        (slope <= 0.67, "outcomes_narrower_than_predicted"),
        ok_state="spread_calibrated",
        calibration_slope=round(slope, 4),
    )
