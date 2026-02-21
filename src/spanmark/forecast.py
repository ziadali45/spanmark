"""Deterioration forecasting from element condition states.

Each year a fixed share of quantity moves one state worse
(cs1->cs2->cs3->cs4), with rates by element kind. The model is
deliberately transparent: the same arithmetic a reader can check by
hand, no fitted black box. It answers planning questions ("when does
this deck cross 10% severe?"), not safety questions.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    require_above,
    require_below,
    require_cents,
    require_count,
    require_finite_range,
    require_fleet,
    require_months,
    require_nonnegative,
    require_population,
    require_positive,
    require_sample_count,
    require_share,
    verdict_result,
)

# Annual share moving one state worse, by kind. Bearings and joints
# wear fastest; foundations slowest.
ANNUAL_RATES: dict[str, float] = {
    "deck": 0.03,
    "girder": 0.015,
    "bearing": 0.05,
    "pier": 0.01,
    "abutment": 0.01,
    "expansion_joint": 0.06,
    "railing": 0.04,
    "cable": 0.02,
    "hanger": 0.02,
    "foundation": 0.005,
    "approach_slab": 0.035,
    "drainage": 0.045,
}
DEFAULT_RATE = 0.02


def _step(state: list[float], rate: float) -> list[float]:
    """One year of Markov drift: each state sheds a share worse-ward.

    The moves are taken from the opening quantities, so a
    quantity cannot travel two states in a single year.
    """
    moves = [state[index] * rate for index in range(3)]
    return [
        state[0] - moves[0],
        state[1] + moves[0] - moves[1],
        state[2] + moves[1] - moves[2],
        state[3] + moves[2],
    ]


def _row_state(element: dict[str, Any]) -> tuple[float, float, float, float]:
    return (
        float(element["cs1"]),
        float(element["cs2"]),
        float(element["cs3"]),
        float(element["cs4"]),
    )


def project_states(
    kind: str, cs1: float, cs2: float, cs3: float, cs4: float, years: int
) -> dict[str, float]:
    horizon = require_count(years, "years", max_count=100, min_count=0)
    rate = ANNUAL_RATES.get(kind, DEFAULT_RATE)
    state = [cs1, cs2, cs3, cs4]
    for _ in range(horizon):
        state = _step(state, rate)
    return {key: round(state[index], 4) for index, key in enumerate(("cs1", "cs2", "cs3", "cs4"))}


def element_forecast(store: Store, element_id: int, *, years: int) -> dict[str, Any]:
    element = store.require_row("elements", element_id)
    projected = project_states(str(element["kind"]), *_row_state(element), years)
    quantity = float(element["quantity"])
    return verdict_result(
        ok_state="element_forecast_projected",
        element_id=element_id,
        kind=element["kind"],
        years=years,
        **projected,
        cs4_pct=round(100.0 * projected["cs4"] / quantity, 2),
    )


def bridge_forecast(store: Store, bridge_id: int, *, years: int) -> dict[str, Any]:
    bridge = store.require_row("bridges", bridge_id)
    elements = store.fetch_all(
        "SELECT e.* FROM elements e JOIN spans s ON s.id = e.span_id "
        "WHERE s.bridge_id = ? ORDER BY e.id",
        (bridge_id,),
    )
    totals = {"cs1": 0.0, "cs2": 0.0, "cs3": 0.0, "cs4": 0.0}
    quantity = 0.0
    for element in elements:
        projected = project_states(str(element["kind"]), *_row_state(element), years)
        quantity += float(element["quantity"])
        for key in totals:
            totals[key] += projected[key]
    return verdict_result(
        ok_state="bridge_forecast_projected",
        bridge_id=bridge_id,
        bridge_code=bridge["code"],
        years=years,
        elements=len(elements),
        **{key: round(value, 4) for key, value in totals.items()},
        cs4_pct=round(100.0 * totals["cs4"] / quantity, 2) if quantity else 0.0,
    )


def years_until_severe(
    store: Store, element_id: int, *, threshold_pct: float = 10.0
) -> dict[str, Any]:
    """First year the element's cs4 share reaches the threshold."""
    threshold = require_positive(threshold_pct, "threshold_pct", max_value=100.0)
    element = store.require_row("elements", element_id)
    quantity = float(element["quantity"])
    rate = ANNUAL_RATES.get(str(element["kind"]), DEFAULT_RATE)
    state = list(_row_state(element))
    for years in range(0, 101):
        severe_pct = 100.0 * round(state[3], 4) / quantity
        if severe_pct >= threshold:
            return verdict_result(
                ok_state="severe_threshold_reached",
                element_id=element_id,
                threshold_pct=threshold,
                years=years,
                cs4_pct=round(severe_pct, 2),
            )
        state = _step(state, rate)
    return verdict_result(
        ok_state="severe_threshold_beyond_horizon",
        element_id=element_id,
        threshold_pct=threshold,
        years=None,
    )


def intervention_window(
    *,
    cs3: float,
    cs4: float,
    quantity: float,
    annual_rate: float,
    repair_cost_cents: int,
    escalation_per_severe_share: float,
    discount_pct: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Cheapest year to intervene before severe quantity prices it up.

    Waiting discounts the repair bill but lets cs3 quantity
    fall into cs4, and every severe share point escalates the
    scope. Scanning each candidate year against the drift
    finds where the two forces cross; intervening after the
    crossing pays escalation faster than discounting saves.
    """
    poor = require_finite_range(cs3, "cs3", 0.0, 1_000_000.0)
    severe = require_finite_range(cs4, "cs4", 0.0, 1_000_000.0)
    total = require_positive(quantity, "quantity", max_value=1_000_000.0)
    require_below(poor + severe, "cs3 plus cs4", total, "quantity", allow_equal=True)
    rate = require_finite_range(annual_rate, "annual_rate", 0.0, 0.5)
    base_cost = require_cents(repair_cost_cents, "repair_cost_cents", allow_zero=False)
    escalation = require_finite_range(
        escalation_per_severe_share, "escalation_per_severe_share", 0.0, 10.0
    )
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 25.0) / 100.0
    horizon = require_count(horizon_years, "horizon_years", max_count=50, min_count=0)
    best_year = 0
    best_cost = float("inf")
    cost_now = 0.0
    severe_at_best = severe
    for year in range(horizon + 1):
        scope = base_cost * (1.0 + escalation * severe / total)
        present = scope / (1.0 + discount) ** year
        if year == 0:
            cost_now = present
        if present < best_cost:
            best_year, best_cost, severe_at_best = year, present, severe
        severe += rate * poor
        poor *= 1.0 - rate
    saving_share = (cost_now - best_cost) / cost_now if cost_now else 0.0
    return verdict_result(
        (best_year == 0, "intervene_now_escalation_outruns_discount"),
        (best_year == horizon, "defer_beyond_horizon_still_cheaper"),
        ok_state="window_opens_at_best_year",
        best_year=best_year,
        best_cost_cents=round(best_cost),
        cost_now_cents=round(cost_now),
        saving_share=round(saving_share, 4),
        severe_pct_at_best=round(100.0 * severe_at_best / total, 2),
    )


# Condition-state weights for a single index: cs2 quantity is
# serviceable but aged, cs3 is poor, cs4 earns nothing. The
# weights are stated once so every outlook prices the same
# drift in the same points.
_INDEX_WEIGHTS = (100.0, 75.0, 40.0, 0.0)


def _condition_index(state: list[float], total: float) -> float:
    weighted = sum(
        weight * quantity for weight, quantity in zip(_INDEX_WEIGHTS, state, strict=True)
    )
    return weighted / total


def _quantities(cs1: float, cs2: float, cs3: float, cs4: float) -> list[float]:
    """Validated condition quantities, total checked once."""
    quantities = [
        require_finite_range(value, name, 0.0, 1_000_000.0)
        for value, name in ((cs1, "cs1"), (cs2, "cs2"), (cs3, "cs3"), (cs4, "cs4"))
    ]
    require_above(sum(quantities), "condition quantities total", 0.0, "zero")
    return quantities


def condition_index_outlook(
    *,
    cs1: float,
    cs2: float,
    cs3: float,
    cs4: float,
    annual_rate: float,
    floor_index: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Weighted condition index now, at horizon, and its floor year.

    A cs4 share alone hides how much quantity is queueing in
    cs3 behind it; the weighted index falls as soon as good
    quantity ages, so the year it crosses a stated floor is
    an earlier warning than the severe threshold. Scanning
    the same Markov drift year by year names that crossing
    without pretending the drift is a fitted curve.
    """
    quantities = _quantities(cs1, cs2, cs3, cs4)
    total = sum(quantities)
    rate = require_finite_range(annual_rate, "annual_rate", 0.0, 0.5)
    floor = require_finite_range(floor_index, "floor_index", 0.0, 100.0)
    horizon = require_count(horizon_years, "horizon_years", max_count=100, min_count=0)
    index_now = _condition_index(quantities, total)
    state = quantities
    crossing_year: int | None = 0 if index_now < floor else None
    for year in range(1, horizon + 1):
        state = _step(state, rate)
        if crossing_year is None and _condition_index(state, total) < floor:
            crossing_year = year
    index_at_horizon = _condition_index(state, total)
    decay_per_year = (index_now - index_at_horizon) / horizon if horizon else 0.0
    return verdict_result(
        (crossing_year == 0, "already_below_floor"),
        (crossing_year is not None, "crosses_floor_within_horizon"),
        ok_state="holds_above_floor",
        index_now=round(index_now, 2),
        index_at_horizon=round(index_at_horizon, 2),
        decay_points_per_year=round(decay_per_year, 3),
        years_until_floor=crossing_year,
    )


def treatment_effect(
    *,
    cs1: float,
    cs2: float,
    cs3: float,
    cs4: float,
    annual_rate: float,
    treatment_year: int,
    treated_share: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Condition at the horizon with and without one treatment.

    A preservation treatment does not stop deterioration; it
    resets the treated share of cs2 and cs3 quantity back to
    cs1 in the year it is applied, and the Markov drift then
    resumes from the improved state. Comparing the horizon
    index against the untreated path prices the treatment in
    condition points bought, and dividing by the treated
    share states the return per unit of work, which is how
    a programme manager chooses between treating more
    elements lightly and fewer elements thoroughly. Timing
    matters in the arithmetic itself: treating early resets
    quantity that would have drifted anyway, treating late
    leaves less horizon for the benefit to compound, and
    the same treatment at different years is genuinely a
    different purchase. The severe share is reported beside
    the index because a treatment that lifts the index by
    polishing cs2 while cs4 keeps growing has improved the
    average and ignored the liability.
    """
    opening = _quantities(cs1, cs2, cs3, cs4)
    total_quantity = sum(opening)
    drift_rate = require_finite_range(annual_rate, "annual_rate", 0.0, 0.5)
    treat_at = require_count(treatment_year, "treatment_year", max_count=100, min_count=0)
    share_treated = require_share(treated_share, "treated_share")
    horizon = require_count(horizon_years, "horizon_years", max_count=100, min_count=0)
    untreated = opening
    for _year in range(horizon):
        untreated = _step(untreated, drift_rate)
    treated = opening
    for year in range(1, horizon + 1):
        treated = _step(treated, drift_rate)
        if year == treat_at:
            reset = share_treated * (treated[1] + treated[2])
            treated = [
                treated[0] + reset,
                treated[1] * (1.0 - share_treated),
                treated[2] * (1.0 - share_treated),
                treated[3],
            ]
    index_untreated = _condition_index(untreated, total_quantity)
    index_treated = _condition_index(treated, total_quantity)
    points_bought = index_treated - index_untreated
    return verdict_result(
        (treat_at > horizon, "treatment_after_horizon_no_effect"),
        (points_bought <= 0.0, "treatment_buys_no_condition"),
        (points_bought >= 5.0, "treatment_buys_substantial_condition"),
        ok_state="treatment_buys_modest_condition",
        index_without_treatment=round(index_untreated, 2),
        index_with_treatment=round(index_treated, 2),
        condition_points_bought=round(points_bought, 2),
        severe_share_without=round(untreated[3] / total_quantity, 4),
        severe_share_with=round(treated[3] / total_quantity, 4),
    )


def forecast_skill(
    *,
    forecasts_made: int,
    forecasts_within_tolerance: int,
    mean_error_points: float,
    mean_absolute_error_points: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Whether past forecasts earned trust at this horizon.

    A forecast model that has never been scored against
    outcomes is an opinion with arithmetic attached.
    Scoring separates bias from noise: mean error near
    zero with large absolute error is an honest model
    in a variable world, while mean error near the
    absolute error is a model that is wrong the same
    way every time — usually optimistic, because
    deterioration models are calibrated on bridges that
    received treatment the forecast assumed away. The
    within-tolerance share states the practical
    question a planner asks: how often was the number
    close enough to budget against.
    """
    made = require_finite_range(float(forecasts_made), "forecasts_made", 1.0, 1_000_000.0)
    within = require_finite_range(
        float(forecasts_within_tolerance), "forecasts_within_tolerance", 0.0, 1_000_000.0
    )
    bias = require_finite_range(mean_error_points, "mean_error_points", -100.0, 100.0)
    absolute = require_finite_range(
        mean_absolute_error_points, "mean_absolute_error_points", 0.0, 100.0
    )
    horizon = require_finite_range(horizon_years, "horizon_years", 0.0, 100.0)
    within_share = within / made
    bias_ratio = abs(bias) / absolute if absolute else 0.0
    return verdict_result(
        (made < 10, "too_few_forecasts_scored_to_judge"),
        (bias_ratio >= 0.8 and bias > 0, "forecasts_systematically_optimistic"),
        (bias_ratio >= 0.8, "forecasts_systematically_pessimistic"),
        (within_share >= 0.8, "forecast_skill_budgetable"),
        (within_share < 0.5, "forecasts_rarely_within_tolerance"),
        ok_state="forecast_skill_partial",
        within_tolerance_share=round(within_share, 4),
        bias_ratio=round(bias_ratio, 4),
        mean_error_points=bias,
        horizon_years=horizon,
    )


def forecast_horizon_honesty(
    *,
    horizon_years: float,
    inspection_interval_years: float,
    deterioration_rate_uncertainty_share: float,
    treatments_assumed: int,
    treatments_funded_share: float,
) -> dict[str, Any]:
    """Whether a forecast horizon outruns its evidence.

    A thirty-year forecast from six-year inspection
    intervals extrapolates five observations into a
    generation. Rate uncertainty compounds with
    horizon, so the honest output widens; a point
    forecast at long horizon with narrow stated
    uncertainty is precision theatre. Treatments
    assumed but unfunded bend the curve toward a
    future nobody bought.
    """
    horizon = require_finite_range(horizon_years, "horizon_years", 0.0, 1_000.0)
    interval = require_finite_range(
        inspection_interval_years, "inspection_interval_years", 0.1, 100.0
    )
    uncertainty = require_finite_range(
        deterioration_rate_uncertainty_share, "deterioration_rate_uncertainty_share", 0.0, 10.0
    )
    treatments = require_finite_range(
        float(treatments_assumed), "treatments_assumed", 0.0, 100_000.0
    )
    funded = require_share(treatments_funded_share, "treatments_funded_share")
    intervals_spanned = horizon / interval
    compounded = uncertainty * intervals_spanned**0.5
    return verdict_result(
        (treatments > 0 and funded < 0.5, "forecast_assumes_unfunded_treatments"),
        (
            intervals_spanned >= 5.0 and compounded >= 0.5,
            "horizon_outruns_evidence_widen_bands",
        ),
        (intervals_spanned >= 5.0, "long_horizon_from_few_observations"),
        (horizon <= interval, "horizon_within_one_inspection_cycle"),
        ok_state="forecast_horizon_proportionate",
        inspection_intervals_spanned=round(intervals_spanned, 2),
        compounded_uncertainty_share=round(compounded, 4),
        treatments_funded_share=funded,
    )


def severe_share_uncertainty(
    *,
    initial_severe_share: float,
    annual_entry_share: float,
    years: int,
    effective_elements: int,
    rate_uncertainty_share: float,
    threshold_share: float,
) -> dict[str, Any]:
    """Severe-condition share with its uncertainty kept visible.

    The expected share compounds the annual entry rate
    over the sound remainder. Two uncertainties then
    widen it: the entry rate is itself an estimate, and
    a finite element count means the realised share
    scatters around the expectation. Reporting only the
    expectation would let a threshold crossing look
    certain when it is merely likely.
    """
    initial = require_share(initial_severe_share, "initial_severe_share")
    entry = require_share(annual_entry_share, "annual_entry_share")
    horizon = require_count(years, "years", max_count=200, min_count=0)
    elements = require_count(effective_elements, "effective_elements", max_count=10_000_000)
    uncertainty = require_share(rate_uncertainty_share, "rate_uncertainty_share")
    threshold = require_share(threshold_share, "threshold_share")

    def expected(rate: float) -> float:
        return 1.0 - (1.0 - initial) * (1.0 - rate) ** horizon

    mean = expected(entry)
    low = expected(entry * (1.0 - uncertainty))
    high = expected(min(entry * (1.0 + uncertainty), 1.0))
    std = math.sqrt(mean * (1.0 - mean) / elements)
    if std == 0.0:
        probability = 1.0 if mean > threshold else 0.0
    else:
        z = (threshold - mean) / (std * math.sqrt(2.0))
        probability = 0.5 * (1.0 - math.erf(z))
    return verdict_result(
        (low > threshold, "severe_share_above_threshold_even_at_low_rate"),
        (probability >= 0.5 - 1e-9, "severe_share_more_likely_than_not_over_threshold"),
        (high > threshold, "severe_share_crosses_threshold_at_high_rate"),
        ok_state="severe_share_below_threshold_with_uncertainty",
        expected_severe_share=round(mean, 4),
        low_rate_severe_share=round(low, 4),
        high_rate_severe_share=round(high, 4),
        sampling_std_share=round(std, 4),
        probability_over_threshold_share=round(probability, 4),
    )


def forecast_calibration(
    *,
    predicted_event_share: float,
    observed_event_share: float,
    sample_count: int,
    tolerance_share: float,
) -> dict[str, Any]:
    """Whether forecast probabilities meant what they said.

    A forecast of twenty percent should happen about
    twenty percent of the time. Calibration error states
    the gap; the binomial spread states whether a gap
    that size is evidence or weather; the Brier score
    keeps sharpness honest, because always forecasting
    the base rate is calibrated and useless.
    """
    predicted = require_share(predicted_event_share, "predicted_event_share")
    observed = require_share(observed_event_share, "observed_event_share")
    sample = require_count(sample_count, "sample_count", max_count=10_000_000)
    tolerance = require_share(tolerance_share, "tolerance_share")
    error = observed - predicted
    std = math.sqrt(predicted * (1.0 - predicted) / sample)
    z = error / std if std else 0.0
    brier = observed * (1.0 - predicted) ** 2 + (1.0 - observed) * predicted**2
    return verdict_result(
        (sample < 30, "too_few_outcomes_to_judge_calibration"),
        (abs(z) >= 2.0, "forecast_probabilities_miscalibrated"),
        (abs(error) > tolerance, "calibration_error_beyond_tolerance"),
        ok_state="forecast_probabilities_calibrated",
        calibration_error_share=round(error, 4),
        binomial_std_share=round(std, 4),
        calibration_z=round(z, 4),
        brier_score=round(brier, 4),
        expected_events=round(predicted * sample, 2),
        observed_events=round(observed * sample, 2),
    )


def deterioration_half_life(
    *,
    annual_loss_share: float,
    current_index: float,
    floor_index: float,
    inspection_interval_years: float,
) -> dict[str, Any]:
    """Years for condition to halve at a proportional rate.

    Proportional deterioration slows as there is less
    left to lose, so linear extrapolation reaches zero
    while the bridge is still standing. Half-life states
    the pace in years a planner can compare with the
    inspection interval: a half-life inside one interval
    means condition can halve unseen.
    """
    rate = require_share(annual_loss_share, "annual_loss_share")
    current = require_finite_range(current_index, "current_index", 0.0, 100.0)
    floor = require_finite_range(floor_index, "floor_index", 0.0, 100.0)
    interval = require_positive(
        inspection_interval_years, "inspection_interval_years", max_value=100.0
    )
    if rate == 0.0 or current == 0.0:
        return verdict_result(
            (True, "no_proportional_deterioration_to_project"),
            half_life_years=None,
            years_to_floor=None,
        )
    decay = math.log(1.0 - rate)
    half_life = math.log(0.5) / decay
    years_to_floor = math.log(floor / current) / decay if 0.0 < floor < current else 0.0
    return verdict_result(
        (floor >= current, "already_at_or_below_floor"),
        (half_life < interval, "condition_can_halve_between_inspections"),
        (years_to_floor < interval, "floor_reached_before_next_inspection"),
        ok_state="deterioration_pace_visible_to_inspections",
        half_life_years=round(half_life, 4),
        years_to_floor=round(years_to_floor, 4),
        index_after_interval=round(current * (1.0 - rate) ** interval, 4),
    )


def ensemble_forecast_spread(
    *,
    model_count: int,
    mean_index: float,
    between_model_std: float,
    within_model_std: float,
    threshold_index: float,
) -> dict[str, Any]:
    """Forecast spread from model disagreement plus noise.

    One model's interval hides the argument between
    models. Between-model spread and within-model noise
    add in quadrature, and the chance of crossing a
    threshold follows from the total — a forecast whose
    models disagree is wider than any of them admits.
    """
    models = require_count(model_count, "model_count", max_count=10_000)
    mean = require_finite_range(mean_index, "mean_index", 0.0, 100.0)
    between = require_finite_range(between_model_std, "between_model_std", 0.0, 100.0)
    within = require_finite_range(within_model_std, "within_model_std", 0.0, 100.0)
    threshold = require_finite_range(threshold_index, "threshold_index", 0.0, 100.0)
    total_std = math.sqrt(between**2 + within**2)
    if total_std == 0.0:
        probability = 1.0 if mean < threshold else 0.0
    else:
        z = (threshold - mean) / (total_std * math.sqrt(2.0))
        probability = 0.5 * (1.0 + math.erf(z))
    return verdict_result(
        (models < 3, "too_few_models_to_call_an_ensemble"),
        (between > within, "models_disagree_more_than_they_scatter"),
        (probability >= 0.5, "more_likely_below_threshold_than_above"),
        ok_state="ensemble_forecast_above_threshold",
        total_std=round(total_std, 4),
        probability_below_threshold_share=round(probability, 4),
        between_share_of_variance=round(between**2 / total_std**2, 4) if total_std else 0.0,
    )


def weibull_failure_forecast(
    *,
    shape: float,
    scale_years: float,
    age_years: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Failure chance over a horizon, given survival to now.

    Weibull shape above one means wear-out: hazard
    rises with age, so a survivor's next decade is
    riskier than its first. Conditioning on survival
    to current age states the chance that matters for
    the plan, not the chance from birth.
    """
    shape_value = require_positive(shape, "shape", max_value=20.0)
    scale = require_positive(scale_years, "scale_years", max_value=10_000.0)
    age = require_finite_range(age_years, "age_years", 0.0, 10_000.0)
    horizon = require_positive(horizon_years, "horizon_years", max_value=10_000.0)
    survived = math.exp(-((age / scale) ** shape_value))
    conditional = 1.0 - math.exp(
        -(((age + horizon) / scale) ** shape_value) + (age / scale) ** shape_value
    )
    hazard_now = (shape_value / scale) * (age / scale) ** (shape_value - 1.0) if age else 0.0
    return verdict_result(
        (conditional >= 0.5, "more_likely_to_fail_than_survive_horizon"),
        (shape_value > 1.5 and age > scale / 2.0, "wear_out_hazard_rising_fast"),
        (conditional >= 0.2, "failure_chance_material_inside_horizon"),
        ok_state="failure_chance_low_inside_horizon",
        conditional_failure_share=round(conditional, 4),
        survival_to_now_share=round(survived, 4),
        hazard_per_year=round(hazard_now, 6),
        median_life_years=round(scale * math.log(2.0) ** (1.0 / shape_value), 2),
    )


def prediction_interval_coverage(
    *,
    intervals_issued: int,
    outcomes_covered: int,
    nominal_coverage_share: float,
) -> dict[str, Any]:
    """Whether forecast intervals cover at their stated rate.

    A ninety percent interval that covers eighty
    percent of outcomes is overconfident by a measured
    amount. Binomial spread states whether the shortfall
    is evidence or weather, so interval width can be
    corrected by fact rather than taste.
    """
    issued = require_count(intervals_issued, "intervals_issued", max_count=10_000_000)
    covered = require_count(outcomes_covered, "outcomes_covered", max_count=10_000_000, min_count=0)
    nominal = require_share(nominal_coverage_share, "nominal_coverage_share")
    require_below(covered, "outcomes_covered", issued, "intervals_issued", allow_equal=True)
    coverage = covered / issued
    std = math.sqrt(nominal * (1.0 - nominal) / issued)
    z = (coverage - nominal) / std if std else 0.0
    return verdict_result(
        (issued < 30, "too_few_intervals_to_judge_coverage"),
        (z <= -2.0, "intervals_overconfident_cover_too_rarely"),
        (z >= 2.0, "intervals_wider_than_needed"),
        ok_state="interval_coverage_as_stated",
        coverage_share=round(coverage, 4),
        coverage_gap_share=round(coverage - nominal, 4),
        coverage_z=round(z, 4),
        expected_covered=round(nominal * issued, 2),
    )


def brier_skill_score(
    *,
    brier_score: float,
    climatology_brier: float,
    cases: int,
) -> dict[str, Any]:
    """Probability forecast skill against climatology.

    A Brier score alone says little; against the score
    of always forecasting the base rate it states
    whether the model knows anything. Negative skill
    means the base rate would have beaten the forecast,
    however sophisticated it looked.
    """
    score = require_share(brier_score, "brier_score")
    climatology = require_positive(climatology_brier, "climatology_brier", max_value=1.0)
    count = require_sample_count(cases, "cases")
    skill = 1.0 - score / climatology
    return verdict_result(
        (count < 30, "too_few_cases_to_judge_skill"),
        (skill < 0, "worse_than_forecasting_base_rate"),
        (skill < 0.1, "skill_marginal_over_climatology"),
        (skill >= 0.4, "skill_strong_over_climatology"),
        ok_state="skill_useful_over_climatology",
        skill_score=round(skill, 4),
        brier_improvement=round(climatology - score, 4),
    )


def ensemble_model_weights(
    *,
    first_rmse: float,
    second_rmse: float,
) -> dict[str, Any]:
    """Inverse-variance weights for two forecast models.

    Weighting models equally wastes the better one's
    accuracy; weighting by inverse error variance is
    the minimum-variance blend when errors are
    independent. The combined error states what the
    blend buys over the best single model.
    """
    first = require_positive(first_rmse, "first_rmse", max_value=1e9)
    second = require_positive(second_rmse, "second_rmse", max_value=1e9)
    first_weight = (1.0 / first**2) / (1.0 / first**2 + 1.0 / second**2)
    combined = math.sqrt(1.0 / (1.0 / first**2 + 1.0 / second**2))
    best = min(first, second)
    return verdict_result(
        (max(first, second) >= best * 3.0, "weaker_model_barely_contributes"),
        (combined >= best * 0.95, "blend_barely_beats_best_model"),
        ok_state="blend_improves_on_both_models",
        first_weight_share=round(first_weight, 4),
        second_weight_share=round(1.0 - first_weight, 4),
        combined_rmse=round(combined, 4),
        improvement_share=round(1.0 - combined / best, 4),
    )


def forecast_bias_correction(
    *,
    mean_error: float,
    rmse: float,
    cases: int,
) -> dict[str, Any]:
    """How much forecast error is systematic bias.

    A model that always overstates condition by three
    points can be corrected for free; random scatter
    cannot. Bias share of RMSE and the corrected error
    state what recalibration buys before anyone funds
    a new model.
    """
    bias = require_finite_range(mean_error, "mean_error", -1e9, 1e9)
    error = require_positive(rmse, "rmse", max_value=1e9)
    count = require_sample_count(cases, "cases")
    require_below(abs(bias), "mean_error magnitude", error, "rmse", allow_equal=True)
    corrected = math.sqrt(error**2 - bias**2)
    return verdict_result(
        (count < 30, "too_few_cases_to_judge_bias"),
        (abs(bias) >= error * 0.8, "error_mostly_systematic_bias"),
        (abs(bias) >= error * 0.4, "bias_material_share_of_error"),
        ok_state="bias_small_share_of_error",
        bias_share_of_rmse=round(abs(bias) / error, 4),
        corrected_rmse=round(corrected, 4),
        rmse_improvement_share=round(1.0 - corrected / error, 4),
    )


def damped_trend_forecast(
    *,
    level: float,
    trend_per_year: float,
    damping_share: float,
    years: int,
) -> dict[str, Any]:
    """Trend forecast that flattens instead of running away.

    Straight-line deterioration eventually predicts
    negative condition or absurd cost. Damping decays
    the trend each year, so long horizons approach a
    floor the planner can defend.
    """
    base = require_finite_range(level, "level", -1e9, 1e9)
    trend = require_finite_range(trend_per_year, "trend_per_year", -1e9, 1e9)
    damping = require_share(damping_share, "damping_share")
    horizon = require_count(years, "years", max_count=500)
    if damping == 1.0:
        factor = float(horizon)
    else:
        factor = damping * (1.0 - damping**horizon) / (1.0 - damping)
    forecast = base + trend * factor
    undamped = base + trend * horizon
    return verdict_result(
        (damping >= 0.98, "almost_no_damping_trend_runs_straight"),
        (abs(undamped - forecast) >= abs(trend) * horizon * 0.5, "damping_halves_trend_effect"),
        ok_state="damped_forecast_workable",
        forecast_level=round(forecast, 2),
        undamped_level=round(undamped, 2),
        trend_factor=round(factor, 4),
    )


def ar1_forecast(
    *,
    last_value: float,
    mean_value: float,
    persistence_share: float,
    steps: int,
    innovation_std: float,
) -> dict[str, Any]:
    """Mean-reverting forecast with widening uncertainty.

    Condition deviations persist but decay toward the
    fleet mean. The AR(1) forecast states that decay
    explicitly, and its interval widens toward the
    unconditional spread instead of pretending the
    future is known.
    """
    last = require_finite_range(last_value, "last_value", -1e9, 1e9)
    mean = require_finite_range(mean_value, "mean_value", -1e9, 1e9)
    persistence = require_finite_range(persistence_share, "persistence_share", -0.99, 0.99)
    horizon = require_count(steps, "steps", max_count=500)
    std = require_nonnegative(innovation_std, "innovation_std", max_value=1e9)
    forecast = mean + persistence**horizon * (last - mean)
    variance_factor = (1.0 - persistence ** (2 * horizon)) / (1.0 - persistence**2)
    forecast_std = std * math.sqrt(max(variance_factor, 0.0))
    return verdict_result(
        (abs(persistence) >= 0.95, "deviations_barely_decay"),
        (abs(forecast - mean) >= abs(last - mean) * 0.9, "forecast_still_far_from_mean"),
        ok_state="mean_reversion_under_way",
        forecast_value=round(forecast, 2),
        forecast_std=round(forecast_std, 2),
        interval_half_width=round(1.96 * forecast_std, 2),
    )


def pinball_loss(
    *,
    quantile_share: float,
    actual: float,
    forecast: float,
) -> dict[str, Any]:
    """Quantile forecast loss, asymmetric by design.

    A P90 cost forecast should be beaten one time in
    ten; pinball loss prices under- and over-forecast
    at the quantile's own exchange rate, so quantile
    forecasts can be compared honestly.
    """
    quantile = require_share(quantile_share, "quantile_share")
    observed = require_finite_range(actual, "actual", -1e12, 1e12)
    predicted = require_finite_range(forecast, "forecast", -1e12, 1e12)
    error = observed - predicted
    loss = quantile * error if error >= 0 else (quantile - 1.0) * error
    return verdict_result(
        (error > 0 and quantile >= 0.9, "actual_beat_high_quantile_forecast"),
        (error > 0, "actual_above_forecast"),
        (error == 0, "forecast_exact"),
        ok_state="actual_below_forecast",
        pinball_loss=round(loss, 4),
        error=round(error, 4),
    )


def forecast_value_added(
    *,
    naive_rmse: float,
    model_rmse: float,
    cases: int,
) -> dict[str, Any]:
    """Whether the model beats repeating the last value.

    Forecast value added over a naive baseline is the
    only honest claim a model can make. Improvement
    share against persistence states whether complexity
    earns its keep.
    """
    naive = require_positive(naive_rmse, "naive_rmse", max_value=1e12)
    model = require_nonnegative(model_rmse, "model_rmse", max_value=1e12)
    count = require_sample_count(cases, "cases")
    improvement = 1.0 - model / naive
    return verdict_result(
        (count < 30, "too_few_cases_to_judge_value"),
        (improvement <= 0, "model_no_better_than_naive"),
        (improvement < 0.05, "value_added_marginal"),
        (improvement >= 0.3, "value_added_strong"),
        ok_state="value_added_useful",
        improvement_share=round(improvement, 4),
        rmse_saved=round(naive - model, 4),
    )


def prediction_interval_width(
    *,
    forecast_std: float,
    z_multiplier: float,
    decision_threshold_gap: float,
) -> dict[str, Any]:
    """Interval width against the gap decisions need.

    A forecast interval wider than the distance
    between act and wait thresholds cannot decide
    anything. Width against that gap states whether
    the forecast is decision-grade or decoration.
    """
    std = require_nonnegative(forecast_std, "forecast_std", max_value=1e12)
    z = require_positive(z_multiplier, "z_multiplier", max_value=10.0)
    gap = require_positive(decision_threshold_gap, "decision_threshold_gap", max_value=1e12)
    width = 2.0 * z * std
    return verdict_result(
        (width > gap * 2.0, "interval_twice_decision_gap"),
        (width > gap, "interval_wider_than_decision_gap"),
        (width < gap * 0.5, "interval_decision_grade"),
        ok_state="interval_workable",
        interval_width=round(width, 4),
        width_to_gap_ratio=round(width / gap, 4),
    )


def forecast_horizon_limit(
    *,
    initial_skill: float,
    decay_share_per_step: float,
    minimum_skill: float,
) -> dict[str, Any]:
    """Steps until forecast skill decays to useless.

    Skill erodes geometrically as the horizon
    stretches. The step where it crosses the
    minimum useful level is the honest limit
    beyond which the forecast is climatology.
    """
    skill = require_share(initial_skill, "initial_skill")
    decay = require_positive(decay_share_per_step, "decay_share_per_step", max_value=1.0)
    minimum = require_share(minimum_skill, "minimum_skill")
    require_below(decay, "decay_share_per_step", 1.0, "one")
    steps = 0.0 if skill <= minimum else math.log(minimum / skill) / math.log(1.0 - decay)
    return verdict_result(
        (steps < 1.0, "skill_already_below_minimum"),
        (steps < 5.0, "useful_horizon_under_five_steps"),
        ok_state="useful_horizon_stated",
        useful_steps=round(steps, 4),
        skill_after_ten_steps=round(skill * (1.0 - decay) ** 10, 4),
    )


def ensemble_diversity(
    *,
    members: int,
    mean_pairwise_correlation: float,
) -> dict[str, Any]:
    """Effective independent members in an ensemble.

    Ten near-identical models are one opinion with
    ten letterheads. Effective count discounts
    correlation so ensemble confidence is claimed
    only for genuinely diverse members.
    """
    count = require_fleet(members, "members")
    correlation = require_finite_range(
        mean_pairwise_correlation, "mean_pairwise_correlation", -1.0, 1.0
    )
    denominator = 1.0 + (count - 1) * correlation
    require_above(denominator, "ensemble denominator", 0.0, "zero")
    effective = count / denominator
    return verdict_result(
        (effective < 1.5 and count >= 4, "ensemble_effectively_single_model"),
        (correlation >= 0.9, "members_near_identical"),
        ok_state="ensemble_diversity_real",
        effective_members=round(effective, 4),
        diversity_share=round(effective / count, 4),
    )


def forecast_revision(
    *,
    previous_forecast: float,
    revised_forecast: float,
    actual: float,
) -> dict[str, Any]:
    """Whether a forecast revision moved toward truth.

    Revisions that chase noise add churn without
    accuracy. Error before and after states
    whether the update earned its disruption
    to plans built on the old number.
    """
    previous = require_finite_range(previous_forecast, "previous_forecast", -1e12, 1e12)
    revised = require_finite_range(revised_forecast, "revised_forecast", -1e12, 1e12)
    outcome = require_finite_range(actual, "actual", -1e12, 1e12)
    error_before = abs(previous - outcome)
    error_after = abs(revised - outcome)
    return verdict_result(
        (error_after > error_before, "revision_moved_away_from_actual"),
        (error_after == error_before, "revision_changed_nothing"),
        ok_state="revision_improved_forecast",
        error_before=round(error_before, 4),
        error_after=round(error_after, 4),
        revision_size=round(revised - previous, 4),
    )


def forecast_anchoring(
    *,
    forecast: float,
    base_rate: float,
    evidence_strength_share: float,
) -> dict[str, Any]:
    """Forecast distance from base rate against evidence.

    Bold departures from the base rate need strong
    evidence. Distance scaled by evidence strength
    states whether the forecast is insight or
    anchoring failure in the other direction.
    """
    estimate = require_share(forecast, "forecast")
    base = require_share(base_rate, "base_rate")
    evidence = require_share(evidence_strength_share, "evidence_strength_share")
    distance = abs(estimate - base)
    justified = evidence * 0.5
    return verdict_result(
        (distance > justified * 2 and evidence < 0.5, "far_from_base_on_weak_evidence"),
        (distance > justified, "departure_exceeds_evidence"),
        ok_state="departure_justified_by_evidence",
        distance_from_base=round(distance, 4),
        justified_distance=round(justified, 4),
    )


def forecast_skill_score(
    *,
    model_rmse: float,
    reference_rmse: float,
) -> dict[str, Any]:
    """Skill against a reference forecast.

    Beating climatology is the entry ticket;
    the skill score states by how much, so
    model upgrades claim only real gains.
    """
    model = require_nonnegative(model_rmse, "model_rmse", max_value=1e12)
    reference = require_positive(reference_rmse, "reference_rmse", max_value=1e12)
    skill = 1.0 - (model / reference) ** 2
    return verdict_result(
        (skill < 0.0, "worse_than_reference"),
        (skill < 0.2, "skill_marginal"),
        ok_state="skill_material",
        skill_score=round(skill, 4),
        rmse_ratio=round(model / reference, 4),
    )


def quantile_crossing_check(
    *,
    lower_quantile: float,
    median: float,
    upper_quantile: float,
) -> dict[str, Any]:
    """Quantile ordering and asymmetry of a forecast.

    Crossed quantiles betray broken post-processing.
    Asymmetry states which tail the forecast
    fears more.
    """
    lower = require_finite_range(lower_quantile, "lower_quantile", -1e12, 1e12)
    middle = require_finite_range(median, "median", -1e12, 1e12)
    upper = require_finite_range(upper_quantile, "upper_quantile", -1e12, 1e12)
    crossed = not (lower <= middle <= upper)
    width = upper - lower
    asymmetry = (upper - middle) / width if width > 0 else None
    return verdict_result(
        (crossed, "quantiles_crossed"),
        (asymmetry is not None and asymmetry >= 0.75, "upper_tail_dominant"),
        ok_state="quantiles_ordered",
        interval_width=round(width, 4),
        upper_share_of_width=round(asymmetry, 4) if asymmetry is not None else None,
    )


def forecast_dispersion(
    *,
    member_forecasts_std: float,
    outcome_std: float,
) -> dict[str, Any]:
    """Ensemble spread against outcome variability.

    Under-dispersive ensembles are overconfident
    in chorus. Spread ratio states whether the
    ensemble knows what it does not know.
    """
    spread = require_nonnegative(member_forecasts_std, "member_forecasts_std", max_value=1e12)
    outcome = require_positive(outcome_std, "outcome_std", max_value=1e12)
    ratio = spread / outcome
    return verdict_result(
        (ratio < 0.5, "ensemble_under_dispersive"),
        (ratio > 1.5, "ensemble_over_dispersive"),
        ok_state="dispersion_calibrated",
        spread_ratio=round(ratio, 4),
    )


def lead_time_skill(
    *,
    skill_at_lead: float,
    skill_at_short_lead: float,
    lead_steps: int,
) -> dict[str, Any]:
    """Skill retained at operational lead time.

    Skill quoted at short lead flatters decisions
    taken earlier. Retention share states what
    survives to the decision horizon.
    """
    skill = require_share(skill_at_lead, "skill_at_lead")
    short = require_positive(skill_at_short_lead, "skill_at_short_lead", max_value=1.0)
    steps = require_count(lead_steps, "lead_steps", max_count=10_000)
    retention = skill / short
    return verdict_result(
        (retention < 0.5, "half_skill_lost_by_lead_time"),
        (skill < 0.1, "skill_negligible_at_lead"),
        ok_state="skill_retained_at_lead",
        retention_share=round(retention, 4),
        lead_steps=steps,
    )


def forecast_update_frequency(
    *,
    updates_per_year: int,
    decision_cycle_months: int,
    data_lag_days: int,
) -> dict[str, Any]:
    """Forecast cadence against decision cycle and lag.

    Forecasts updated slower than decisions
    cycle are history. Cadence and lag state
    whether numbers arrive in time.
    """
    updates = require_count(updates_per_year, "updates_per_year", max_count=10_000)
    cycle = require_months(decision_cycle_months, "decision_cycle_months")
    lag = require_count(data_lag_days, "data_lag_days", max_count=36_500, min_count=0)
    interval_months = 12.0 / updates
    return verdict_result(
        (interval_months > cycle, "forecasts_slower_than_decisions"),
        (lag >= 90, "data_lag_quarter_year"),
        ok_state="cadence_matches_decisions",
        update_interval_months=round(interval_months, 4),
        updates_per_cycle=round(cycle / interval_months, 4),
    )


def scenario_coverage(
    *,
    scenarios_run: int,
    plausible_scenarios: int,
    tail_scenarios: int,
) -> dict[str, Any]:
    """Scenario set coverage of the plausible space.

    Three scenarios are a story, not a span.
    Coverage and tail inclusion state whether
    the set can surprise its authors.
    """
    run = require_population(scenarios_run, "scenarios_run")
    plausible = require_population(plausible_scenarios, "plausible_scenarios")
    tail = require_count(tail_scenarios, "tail_scenarios", max_count=1_000_000, min_count=0)
    require_below(tail, "tail_scenarios", run, "scenarios_run", allow_equal=True)
    coverage = run / plausible
    return verdict_result(
        (tail == 0, "no_tail_scenarios_run"),
        (coverage < 0.25, "quarter_of_plausible_space_covered"),
        ok_state="scenario_coverage_workable",
        coverage_share=round(coverage, 4),
        tail_share=round(tail / run, 4),
    )


def forecast_horizon_value(
    *,
    decisions_per_year: int,
    forecast_horizon_months: int,
    decision_lead_months: int,
) -> dict[str, Any]:
    """Forecast horizon against decision lead time.

    Horizons shorter than the lead time of the
    decisions they feed are decoration. Coverage
    states whether forecasts can matter.
    """
    decisions = require_fleet(decisions_per_year, "decisions_per_year")
    horizon = require_months(forecast_horizon_months, "forecast_horizon_months")
    lead = require_months(decision_lead_months, "decision_lead_months")
    return verdict_result(
        (horizon < lead, "horizon_shorter_than_decision_lead"),
        (horizon < lead * 2, "horizon_barely_covers_lead"),
        ok_state="horizon_covers_decisions",
        coverage_multiple=round(horizon / lead, 4) if lead else None,
        decisions_per_year=decisions,
    )


def prediction_market_calibration(
    *,
    forecast_probability_share: float,
    outcome_frequency_share: float,
    forecasts_made: int,
) -> dict[str, Any]:
    """Stated probabilities against outcome frequency.

    Probabilities that never match frequencies
    are rhetoric. Calibration gap against sample
    size states whether to trust the numbers.
    """
    stated = require_share(forecast_probability_share, "forecast_probability_share")
    frequency = require_share(outcome_frequency_share, "outcome_frequency_share")
    made = require_count(forecasts_made, "forecasts_made", max_count=10_000_000)
    gap = stated - frequency
    return verdict_result(
        (made < 30, "too_few_forecasts_to_judge_calibration"),
        (abs(gap) >= 0.2, "probabilities_badly_calibrated"),
        ok_state="probabilities_calibrated",
        calibration_gap=round(gap, 4),
    )


def trend_extrapolation_risk(
    *,
    observed_years: int,
    extrapolated_years: int,
    annual_change_share: float,
) -> dict[str, Any]:
    """Extrapolation length against observation.

    Projecting twice as far as observed is
    speculation. Ratio and compounded change
    state the exposure.
    """
    observed = require_count(observed_years, "observed_years", max_count=500)
    extrapolated = require_count(extrapolated_years, "extrapolated_years", max_count=500)
    change = require_finite_range(annual_change_share, "annual_change_share", -1.0, 10.0)
    ratio = extrapolated / observed
    return verdict_result(
        (ratio >= 2.0, "extrapolating_twice_the_evidence"),
        (ratio >= 1.0, "extrapolating_beyond_evidence"),
        ok_state="extrapolation_within_evidence",
        extrapolation_ratio=round(ratio, 4),
        compounded_change_share=round((1.0 + change) ** extrapolated - 1.0, 4),
    )


def base_rate_forecast(
    *,
    base_rate_share: float,
    case_specific_share: float,
    weight_on_case_share: float,
) -> dict[str, Any]:
    """Base rate blended with case specifics.

    Ignoring base rates overweights the vivid
    case. Blend against base states the pull.
    """
    base = require_share(base_rate_share, "base_rate_share")
    case = require_share(case_specific_share, "case_specific_share")
    weight = require_share(weight_on_case_share, "weight_on_case_share")
    blended = base * (1.0 - weight) + case * weight
    return verdict_result(
        (weight >= 0.9, "base_rate_ignored"),
        (weight >= 0.7, "case_dominates_base_rate"),
        ok_state="base_rate_respected",
        blended_share=round(blended, 4),
        pull_from_base=round(blended - base, 4),
    )


def forecast_update_value(
    *,
    error_before: float,
    error_after: float,
    updates_per_year: int,
) -> dict[str, Any]:
    """Error reduction from forecast updates.

    Updating forecasts that do not improve
    accuracy is churn. Reduction share states
    whether updates earn their effort.
    """
    before = require_positive(error_before, "error_before", max_value=1e15)
    after = require_nonnegative(error_after, "error_after", max_value=1e15)
    updates = require_count(updates_per_year, "updates_per_year", max_count=10_000)
    reduction = (before - after) / before
    return verdict_result(
        (reduction < 0, "updates_worsen_forecast"),
        (reduction < 0.05, "updates_barely_improve"),
        ok_state="updates_improve_forecast",
        error_reduction_share=round(reduction, 4),
        updates_per_year=updates,
    )


def climatology_skill(
    *,
    forecast_error: float,
    climatology_error: float,
) -> dict[str, Any]:
    """Forecast error against climatology error.

    Beating the long-run average is the
    minimum skill bar. Ratio states whether
    the forecast adds anything.
    """
    forecast_err = require_nonnegative(forecast_error, "forecast_error", max_value=1e15)
    climatology = require_positive(climatology_error, "climatology_error", max_value=1e15)
    ratio = forecast_err / climatology
    return verdict_result(
        (ratio >= 1.0, "no_better_than_climatology"),
        (ratio >= 0.8, "barely_beats_climatology"),
        ok_state="beats_climatology",
        error_ratio=round(ratio, 4),
        skill_share=round(1.0 - ratio, 4),
    )
