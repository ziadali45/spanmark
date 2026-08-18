"""Sampling and detection analytics over inspection records.

The store-backed summaries in ``spanmark.analytics`` report
what the records show. These checks size the looking itself:
how much to inspect before a clean result means anything,
how long queues really wait, and how often recurrence must
be watched before a pattern is believed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_below,
    require_cents,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    verdict_result,
)


def detection_sample_size(
    *,
    defect_prevalence_share: float,
    confidence_share: float,
    elements_available: int,
) -> dict[str, Any]:
    """Elements to inspect to be confident of finding a defect.

    Inspecting a sample and finding nothing proves little
    unless the sample was sized for the prevalence worth
    catching. If five percent of elements carry the defect,
    each clean element multiplies the chance of having
    missed them all by 0.95; the sample that drives that
    product under five percent is the smallest inspection
    whose clean result means anything. When the required
    sample exceeds the elements that exist, the honest
    answer is a census, and the achieved confidence of
    inspecting everything is reported instead of a sample
    size nobody can take.
    """
    prevalence = require_finite_range(
        defect_prevalence_share, "defect_prevalence_share", 0.0001, 1.0
    )
    confidence = require_finite_range(confidence_share, "confidence_share", 0.5, 0.999)
    available = require_count(elements_available, "elements_available", max_count=10_000_000)
    if prevalence >= 1.0:
        required = 1
    else:
        required = math.ceil(math.log(1.0 - confidence) / math.log(1.0 - prevalence))
    inspected = min(required, available)
    achieved = 1.0 - (1.0 - prevalence) ** inspected
    return verdict_result(
        (required > available, "census_required_sample_exceeds_population"),
        (required >= available * 0.8, "sample_nearly_a_census"),
        ok_state="sample_sized_for_prevalence",
        required_sample=required,
        elements_available=available,
        inspected_share=round(inspected / available, 4),
        achieved_confidence_share=round(achieved, 4),
        miss_probability_share=round(1.0 - achieved, 4),
    )


def latency_profile(
    *,
    median_days: float,
    p90_days: float,
    target_days: float,
    share_over_target: float,
    oldest_open_days: float,
) -> dict[str, Any]:
    """Judge a queue by its tail, not its median.

    Median latency flatters every queue: half the work
    is always faster than it, however bad the rest gets.
    The ninetieth percentile and the oldest open item
    are where neglect lives, because the items that wait
    longest are usually the ones nobody wants — the
    awkward defect, the disputed invoice, the bridge
    with no owner. A queue whose median meets target
    while its tail runs multiples past it is not meeting
    target; it is meeting the easy half of target.
    """
    median = require_finite_range(median_days, "median_days", 0.0, 10_000.0)
    p90 = require_finite_range(p90_days, "p90_days", 0.0, 10_000.0)
    target = require_positive(target_days, "target_days", max_value=10_000.0)
    over = require_finite_range(share_over_target, "share_over_target", 0.0, 1.0)
    oldest = require_finite_range(oldest_open_days, "oldest_open_days", 0.0, 100_000.0)
    tail_ratio = p90 / median if median > 0 else 0.0
    return verdict_result(
        (oldest >= target * 10.0, "oldest_item_abandoned"),
        (median <= target and p90 >= target * 3.0, "median_flatters_a_long_tail"),
        (over >= 0.5, "majority_over_target"),
        (p90 <= target, "latency_within_target"),
        ok_state="latency_tail_over_target",
        median_days=median,
        p90_days=p90,
        tail_to_median_ratio=round(tail_ratio, 4),
        share_over_target=over,
        oldest_open_days=oldest,
    )


def recurrence_watch_interval(
    *,
    observed_events: int,
    exposure_years: float,
    prior_rate_per_year: float,
    prior_strength_years: float,
    target_probability_share: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Set a watch interval from a Gamma-Poisson recurrence rate.

    A defect seen three times in ten years is not a rate
    known to three decimal places. The prior carries what
    comparable bridges taught before this one spoke, its
    strength says how many exposure years that lesson is
    worth, and the posterior keeps a short quiet record
    from being read as immunity. The predictive chance
    uses the whole posterior rather than its mean, so
    uncertainty itself shortens the interval when the
    evidence is thin.
    """
    events = require_count(observed_events, "observed_events", max_count=1_000_000, min_count=0)
    exposure = require_positive(exposure_years, "exposure_years", max_value=10_000.0)
    prior_rate = require_finite_range(prior_rate_per_year, "prior_rate_per_year", 0.0, 1_000.0)
    prior_strength = require_positive(
        prior_strength_years, "prior_strength_years", max_value=10_000.0
    )
    target = require_finite_range(
        target_probability_share, "target_probability_share", 0.0001, 0.9999
    )
    horizon = require_positive(horizon_years, "horizon_years", max_value=1_000.0)
    alpha = prior_rate * prior_strength + events
    beta = prior_strength + exposure
    if alpha <= 0.0:
        return verdict_result(
            (True, "no_prior_or_observed_recurrence_evidence"),
            posterior_rate_per_year=0.0,
            probability_within_horizon_share=0.0,
            watch_interval_years=None,
        )
    posterior_rate = alpha / beta
    no_event_share = (beta / (beta + horizon)) ** alpha
    probability = 1.0 - no_event_share
    watch_interval = beta * ((1.0 - target) ** (-1.0 / alpha) - 1.0)
    evidence_share = exposure / beta
    return verdict_result(
        (probability >= 0.5, "recurrence_more_likely_than_not_in_horizon"),
        (prior_rate > 0.0 and posterior_rate >= prior_rate * 2.0, "rate_double_the_prior"),
        (watch_interval < 0.25, "watch_interval_under_a_quarter_year"),
        (evidence_share < 0.25, "prior_still_dominates_the_evidence"),
        ok_state="watch_interval_from_recurrence_evidence",
        posterior_rate_per_year=round(posterior_rate, 4),
        probability_within_horizon_share=round(probability, 4),
        watch_interval_years=round(watch_interval, 4),
        evidence_share=round(evidence_share, 4),
        posterior_events=round(alpha, 4),
        posterior_exposure_years=round(beta, 4),
    )


def estimate_bias_correction(
    *,
    estimates_count: int,
    mean_actual_to_estimate_ratio: float,
    ratio_std: float,
    proposed_estimate_cents: int,
    contingency_share: float,
) -> dict[str, Any]:
    """Correct a new estimate by the house track record.

    Estimates that historically land twenty percent
    under actuals will do so again unless corrected.
    The mean ratio reprices the proposal; the ratio
    spread prices the contingency honestly, because a
    flat ten percent against a known bias is not
    prudence but arithmetic denial.
    """
    count = require_count(estimates_count, "estimates_count", max_count=10_000_000)
    mean_ratio = require_finite_range(
        mean_actual_to_estimate_ratio, "mean_actual_to_estimate_ratio", 0.0, 100.0
    )
    std = require_finite_range(ratio_std, "ratio_std", 0.0, 100.0)
    proposed = require_cents(proposed_estimate_cents, "proposed_estimate_cents")
    contingency = require_share(contingency_share, "contingency_share")
    corrected = proposed * mean_ratio
    upper = proposed * (mean_ratio + 1.645 * std)
    budget = proposed * (1.0 + contingency)
    return verdict_result(
        (count < 10, "too_few_estimates_to_correct_from"),
        (mean_ratio >= 1.25, "estimates_systematically_a_quarter_light"),
        (budget < corrected, "contingency_does_not_cover_known_bias"),
        (budget < upper, "contingency_below_upper_outcome"),
        ok_state="estimate_corrected_and_contingency_holds",
        corrected_estimate_cents=round(corrected),
        upper_outcome_cents=round(upper),
        budget_with_contingency_cents=round(budget),
        shortfall_against_corrected_cents=round(max(corrected - budget, 0.0)),
    )


def defect_concentration(
    *,
    herfindahl_share: float,
    largest_bridge_share: float,
    bridges_with_defects: int,
    total_defects: int,
) -> dict[str, Any]:
    """Whether defects are a fleet problem or a few bridges.

    The Herfindahl sum of squared shares converts to an
    effective bridge count: defects spread evenly over
    twenty bridges behave like twenty, defects piled on
    four behave like four however long the register is.
    Concentration decides whether money goes to a
    programme or to named structures.
    """
    herfindahl = require_share(herfindahl_share, "herfindahl_share")
    largest = require_share(largest_bridge_share, "largest_bridge_share")
    bridges = require_count(bridges_with_defects, "bridges_with_defects", max_count=10_000_000)
    defects = require_count(total_defects, "total_defects", max_count=10_000_000)
    effective = 1.0 / herfindahl if herfindahl else float(bridges)
    even_share = 1.0 / bridges
    return verdict_result(
        (largest >= 0.5, "one_bridge_holds_half_the_defects"),
        (effective <= bridges / 4.0, "defects_concentrated_on_few_bridges"),
        (herfindahl <= even_share * 1.5, "defects_spread_evenly_fleet_wide"),
        ok_state="defect_concentration_moderate",
        effective_bridge_count=round(effective, 2),
        even_share=round(even_share, 4),
        defects_per_bridge=round(defects / bridges, 2),
        largest_bridge_defects=round(largest * defects, 2),
    )


def survival_estimate(
    *,
    at_risk_start: int,
    failures: int,
    censored: int,
    interval_years: float,
) -> dict[str, Any]:
    """Survival over one interval with censoring stated.

    Components still in service at the interval end are
    censored, not immortal: Kaplan-Meier survival counts
    failures against those at risk, and Greenwood's
    variance states how thin the evidence is. Treating
    censored units as survivors forever flatters every
    cohort that was merely young.
    """
    at_risk = require_count(at_risk_start, "at_risk_start", max_count=10_000_000)
    failed = require_count(failures, "failures", max_count=10_000_000, min_count=0)
    censored_count = require_count(censored, "censored", max_count=10_000_000, min_count=0)
    interval = require_positive(interval_years, "interval_years", max_value=500.0)
    require_below(
        failed + censored_count,
        "failures plus censored",
        at_risk,
        "at_risk_start",
        allow_equal=True,
    )
    survival = 1.0 - failed / at_risk
    if failed and at_risk > failed:
        variance = survival**2 * failed / (at_risk * (at_risk - failed))
    else:
        variance = 0.0
    std = math.sqrt(variance)
    hazard = failed / (at_risk * interval)
    return verdict_result(
        (at_risk < 30, "too_few_at_risk_for_survival_estimate"),
        (survival < 0.8, "survival_below_eighty_percent_in_interval"),
        (censored_count > at_risk / 2, "most_of_cohort_censored_evidence_thin"),
        ok_state="survival_estimate_workable",
        survival_share=round(survival, 4),
        greenwood_std=round(std, 4),
        annual_hazard_share=round(hazard, 4),
        still_at_risk=at_risk - failed - censored_count,
    )


def regression_to_mean_check(
    *,
    selected_mean_index: float,
    population_mean_index: float,
    reliability_share: float,
    threshold_index: float,
) -> dict[str, Any]:
    """How much improvement is just regression to the mean.

    Bridges selected for being worst will look better at
    re-inspection even if nothing was done, because part
    of their score was noise. Reliability states the
    share that persists; the expected retest mean keeps
    treatment claims honest against that baseline.
    """
    selected = require_finite_range(selected_mean_index, "selected_mean_index", 0.0, 100.0)
    population = require_finite_range(population_mean_index, "population_mean_index", 0.0, 100.0)
    reliability = require_share(reliability_share, "reliability_share")
    threshold = require_finite_range(threshold_index, "threshold_index", 0.0, 100.0)
    expected = population + reliability * (selected - population)
    free_gain = expected - selected
    return verdict_result(
        (reliability < 0.5, "selection_mostly_noise_expect_large_rebound"),
        (expected >= threshold and selected < threshold, "crosses_threshold_on_noise_alone"),
        (free_gain >= 5.0, "five_points_of_free_improvement_expected"),
        ok_state="regression_effect_small",
        expected_retest_index=round(expected, 4),
        free_gain_points=round(free_gain, 4),
        persistent_gap_points=round(population - expected, 4),
    )


def false_discovery_estimate(
    *,
    tests_run: int,
    significant_results: int,
    alpha_share: float,
    true_effect_share: float,
) -> dict[str, Any]:
    """Share of significant findings expected to be false.

    Screening a hundred defect patterns at five percent
    significance manufactures false alarms by arithmetic.
    Expected false positives against significant results
    states the false discovery share, so a finding list
    can be read with its contamination priced in.
    """
    tests = require_count(tests_run, "tests_run", max_count=10_000_000)
    significant = require_count(
        significant_results, "significant_results", max_count=10_000_000, min_count=0
    )
    alpha = require_share(alpha_share, "alpha_share")
    true_share = require_share(true_effect_share, "true_effect_share")
    require_below(significant, "significant_results", tests, "tests_run", allow_equal=True)
    expected_false = tests * (1.0 - true_share) * alpha
    fdr = expected_false / significant if significant else 0.0
    return verdict_result(
        (significant == 0, "no_significant_results_to_judge"),
        (fdr >= 0.5, "half_the_findings_expected_false"),
        (fdr >= 0.2, "false_discovery_share_material"),
        ok_state="false_discovery_share_low",
        expected_false_positives=round(expected_false, 2),
        false_discovery_share=round(min(fdr, 1.0), 4),
        expected_true_positives=round(max(significant - expected_false, 0.0), 2),
    )
