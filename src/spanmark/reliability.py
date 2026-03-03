"""Reliability: failure probability and redundancy.

Safety factors hide the question owners actually ask: how
likely is failure before the next intervention, and how
much does a second load path buy? A Weibull life model
answers the first; parallel-system arithmetic answers the
second, with the correlation caveat stated where it bites.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_below,
    require_cents,
    require_count,
    require_finite_range,
    require_nonnegative,
    require_positive,
    require_share,
    require_whole,
    verdict_result,
)


def _weibull_inputs(
    age_years: float, characteristic_life_years: float, shape: float
) -> tuple[float, float, float]:
    """Validated age, characteristic life, and shape for Weibull screens.

    Both the forward probability and the inverse quantile
    judge the same cohort; validating the triple once keeps
    their bounds from drifting apart, which would let one
    screen accept a shape the other rejects for the same
    bridge stock.
    """
    age = require_nonnegative(age_years, "age_years", max_value=500.0)
    life = require_positive(
        characteristic_life_years, "characteristic_life_years", max_value=1_000.0
    )
    beta = require_finite_range(shape, "shape", 0.1, 10.0)
    return age, life, beta


def weibull_failure_probability(
    *,
    age_years: float,
    characteristic_life_years: float,
    shape: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Probability of failure inside the horizon, given survival to now.

    The conditional form matters: a bridge that has already
    survived sixty years is not the average of its cohort,
    and pricing its next decade as if it were overstates
    the risk the owner carries.
    """
    age, life, beta = _weibull_inputs(age_years, characteristic_life_years, shape)
    horizon = require_positive(horizon_years, "horizon_years", max_value=200.0)
    survived = math.exp(-((age / life) ** beta))
    survives_horizon = math.exp(-(((age + horizon) / life) ** beta))
    conditional = 1.0 - survives_horizon / survived if survived else 1.0
    annual_hazard = (beta / life) * (age / life) ** (beta - 1.0) if age else 0.0
    return verdict_result(
        (conditional > 0.20, "failure_likely"),
        (conditional > 0.05, "failure_credible"),
        (conditional > 0.01, "failure_possible"),
        survival_to_date=round(survived, 4),
        failure_probability=round(conditional, 4),
        annual_hazard=round(annual_hazard, 5),
    )


def redundancy_benefit(
    *,
    single_path_failure_probability: float,
    paths: int,
    correlation_share: float,
) -> dict[str, Any]:
    """System failure probability with parallel load paths.

    Independent paths multiply their failure probabilities;
    shared causes — one flood, one fire, one design error —
    do not. The correlation share splits the probability
    into the part redundancy can cure and the part it cannot.
    """
    single = require_share(single_path_failure_probability, "single_path_failure_probability")
    count = require_count(paths, "paths", max_count=10)
    correlation = require_share(correlation_share, "correlation_share")
    common_cause = single * correlation
    independent = (single * (1.0 - correlation)) ** count
    system = common_cause + (1.0 - common_cause) * independent
    improvement = single / system if system else 999.0
    return verdict_result(
        (correlation > 0.5, "common_cause_dominates"),
        (improvement < 2.0, "redundancy_weak"),
        system_failure_probability=round(system, 6),
        common_cause_share=round(common_cause / system, 4) if system else 0.0,
        improvement_factor=round(improvement, 2),
    )


def _binomial_survival(total: int, required: int, failure: float) -> float:
    """Probability at least the required count of lines survive."""
    return sum(
        math.comb(total, sound) * (1.0 - failure) ** sound * failure ** (total - sound)
        for sound in range(required, total + 1)
    )


def girder_line_survival(
    *,
    girder_lines: int,
    lines_required: int,
    line_failure_probability: float,
) -> dict[str, Any]:
    """Survival of a deck carried by parallel girder lines.

    A two-girder bridge is fracture-critical: either line
    failing drops the span. A five-girder deck that needs
    three sound lines tolerates two losses, and the binomial
    sum over surviving counts prices that tolerance exactly
    instead of by the redundancy slogan. Independence is
    the stated assumption; shared corrosion or one overload
    event breaks it, which the state names when the margin
    is a single line.
    """
    total = require_count(girder_lines, "girder_lines", max_count=24)
    required = require_count(lines_required, "lines_required", max_count=24)
    require_below(required, "lines_required", total, "girder_lines", allow_equal=True)
    failure = require_share(line_failure_probability, "line_failure_probability")
    system_survival = _binomial_survival(total, required, failure)
    spare = total - required
    return verdict_result(
        (spare == 0, "fracture_critical_no_spare_line"),
        (spare == 1, "one_spare_line_only"),
        ok_state="load_path_redundancy_present",
        girder_lines=total,
        lines_required=required,
        spare_lines=spare,
        system_survival_probability=round(system_survival, 6),
        system_failure_probability=round(1.0 - system_survival, 6),
    )


def inspection_interval(
    *,
    defect_arrival_rate_per_year: float,
    inspection_cost_cents: int,
    failure_cost_cents: int,
    detection_share: float,
    current_interval_years: float,
) -> dict[str, Any]:
    """Inspection interval balancing visit cost against undetected defects.

    Defects arrive at a steady rate and sit undetected for
    half the interval on average; each undetected defect-year
    carries its share of the failure cost. Annual cost is
    visits plus that exposure, minimised where the marginal
    visit buys exactly its worth of detection — the square
    root rule stated here so the interval can be argued
    from rates rather than inherited from habit.
    """
    arrival = require_positive(
        defect_arrival_rate_per_year, "defect_arrival_rate_per_year", max_value=100.0
    )
    visit = require_cents(inspection_cost_cents, "inspection_cost_cents", allow_zero=False)
    failure = require_cents(failure_cost_cents, "failure_cost_cents", allow_zero=False)
    detection = require_positive(detection_share, "detection_share", max_value=1.0)
    current = require_positive(current_interval_years, "current_interval_years", max_value=50.0)
    exposure_rate = arrival * failure * detection

    def annual_cost(interval: float) -> float:
        return visit / interval + exposure_rate * interval / 2.0

    optimal = math.sqrt(2.0 * visit / exposure_rate)
    optimal_cost = annual_cost(optimal)
    current_cost = annual_cost(current)
    saving_share = (current_cost - optimal_cost) / current_cost if current_cost else 0.0
    return verdict_result(
        (optimal < 0.5, "inspect_more_than_twice_a_year"),
        (current > optimal * 1.5, "current_interval_too_long"),
        (current < optimal / 1.5, "current_interval_wastefully_short"),
        ok_state="current_interval_near_optimal",
        optimal_interval_years=round(optimal, 3),
        optimal_annual_cost_cents=round(optimal_cost),
        current_annual_cost_cents=round(current_cost),
        saving_share=round(saving_share, 4),
    )


def remaining_life_quantile(
    *,
    age_years: float,
    characteristic_life_years: float,
    shape: float,
    target_failure_probability: float,
) -> dict[str, Any]:
    """Years until conditional failure probability reaches a target.

    A failure probability over a stated horizon answers the
    question backwards: owners usually hold a risk appetite
    and ask how long they have. Inverting the conditional
    Weibull survival gives that year directly. Shape above
    one means wear-out, so the remaining quantile shrinks
    faster than the calendar; shape below one means infant
    mortality, and a survivor's remaining life actually
    stretches as the weak cohort members fail around it.
    """
    age, life, beta = _weibull_inputs(age_years, characteristic_life_years, shape)
    target = require_positive(
        target_failure_probability, "target_failure_probability", max_value=1.0
    )
    require_below(target, "target_failure_probability", 1.0, "one")
    survived_exponent = (age / life) ** beta
    target_exponent = survived_exponent - math.log(1.0 - target)
    quantile_age = life * target_exponent ** (1.0 / beta)
    remaining = max(quantile_age - age, 0.0)
    return verdict_result(
        (beta > 1.5, "wear_out_quantile_closing_fast"),
        (beta < 0.8, "survivor_quantile_stretching"),
        (remaining < 5.0, "target_probability_near"),
        ok_state="quantile_beyond_planning_horizon",
        remaining_years_to_target=round(remaining, 2),
        age_at_target_years=round(quantile_age, 2),
        target_failure_probability=target,
    )


def common_cause_exposure(
    *,
    redundant_elements: int,
    shared_environment_share: float,
    shared_material_batch_share: float,
    inspection_method_same_share: float,
    independent_failure_probability: float,
) -> dict[str, Any]:
    """Whether redundancy survives common-cause failure.

    Parallel elements that share environment,
    material batch, and inspection blind spots fail
    together in the ways that matter. The beta
    factor — the share of failure probability that
    is common — states how much of the redundancy
    arithmetic survives contact with reality.
    """
    elements = require_whole(
        redundant_elements, "redundant_elements", max_value=100_000.0, min_value=1.0
    )
    environment = require_share(shared_environment_share, "shared_environment_share")
    batch = require_share(shared_material_batch_share, "shared_material_batch_share")
    method = require_share(inspection_method_same_share, "inspection_method_same_share")
    probability = require_share(independent_failure_probability, "independent_failure_probability")
    beta = min(1.0, 0.5 * environment + 0.3 * batch + 0.2 * method)
    system_failure = beta * probability + (1.0 - beta) * probability**elements
    return verdict_result(
        (beta >= 0.5, "redundancy_mostly_common_cause"),
        (environment >= 0.8, "shared_environment_defeats_redundancy"),
        (beta <= 0.1, "redundancy_genuinely_independent"),
        ok_state="common_cause_material_but_partial",
        beta_factor=round(beta, 4),
        system_failure_probability=round(system_failure, 6),
        redundant_elements=int(elements),
    )


def proof_load_value(
    *,
    prior_failure_share: float,
    proof_load_factor: float,
    test_cost_cents: int,
    failure_cost_cents: int,
) -> dict[str, Any]:
    """Proof loading against failure risk retired.

    Surviving a proof load truncates the weak
    tail. Risk reduction against test cost
    states whether proving pays.
    """
    prior = require_share(prior_failure_share, "prior_failure_share")
    factor = require_positive(proof_load_factor, "proof_load_factor", max_value=10.0)
    test_cost = require_cents(test_cost_cents, "test_cost_cents")
    failure_cost = require_cents(failure_cost_cents, "failure_cost_cents", allow_zero=False)
    posterior = prior / (factor * factor) if factor > 1.0 else prior
    saving = (prior - posterior) * failure_cost
    return verdict_result(
        (factor <= 1.0, "proof_load_not_above_service"),
        (saving > test_cost, "proof_load_pays"),
        ok_state="proof_load_marginal",
        posterior_failure_share=round(posterior, 6),
        expected_saving_cents=round(saving),
    )


def fatigue_life_fraction(
    *,
    cycles_applied: int,
    cycles_to_failure: int,
    stress_range_mpa: float,
    fatigue_limit_mpa: float,
) -> dict[str, Any]:
    """Miner damage fraction from applied cycles.

    Damage accumulates linearly in cycles and
    cubically in stress range. Fraction states
    life consumed.
    """
    applied = require_count(cycles_applied, "cycles_applied", max_count=10**12, min_count=0)
    capacity = require_count(cycles_to_failure, "cycles_to_failure", max_count=10**12)
    stress = require_positive(stress_range_mpa, "stress_range_mpa", max_value=10_000.0)
    limit = require_positive(fatigue_limit_mpa, "fatigue_limit_mpa", max_value=10_000.0)
    fraction = applied / capacity
    return verdict_result(
        (fraction >= 1.0, "fatigue_life_exhausted"),
        (stress > limit and fraction >= 0.5, "half_fatigue_life_consumed"),
        ok_state="fatigue_life_remaining",
        damage_fraction=round(fraction, 6),
        stress_ratio=round(stress / limit, 4),
    )


def series_system_reliability(
    *,
    component_reliability_share: float,
    components: int,
) -> dict[str, Any]:
    """Series system reliability over components.

    Every link must hold in series. Product
    reliability states how fast chains decay.
    """
    reliability = require_share(component_reliability_share, "component_reliability_share")
    count = require_count(components, "components", max_count=100_000)
    system = reliability**count
    return verdict_result(
        (system < 0.8, "series_system_unreliable"),
        (system < 0.95, "series_system_fragile"),
        ok_state="series_system_reliable",
        system_reliability=round(system, 6),
        failure_share=round(1.0 - system, 6),
    )


def parallel_system_reliability(
    *,
    component_reliability_share: float,
    components: int,
) -> dict[str, Any]:
    """Parallel system reliability over components.

    One surviving path carries the load.
    Complement product states redundancy value.
    """
    reliability = require_share(component_reliability_share, "component_reliability_share")
    count = require_count(components, "components", max_count=100_000)
    system = 1.0 - (1.0 - reliability) ** count
    return verdict_result(
        (count == 1, "no_parallel_redundancy"),
        (system < 0.99, "parallel_system_still_fragile"),
        ok_state="parallel_system_reliable",
        system_reliability=round(system, 6),
        failure_share=round(1.0 - system, 6),
    )
