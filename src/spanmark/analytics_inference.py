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
