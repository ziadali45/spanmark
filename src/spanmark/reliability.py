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

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)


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
    age = require_finite_range(age_years, "age_years", 0.0, 500.0)
    life = require_positive(
        characteristic_life_years, "characteristic_life_years", max_value=1_000.0
    )
    beta = require_finite_range(shape, "shape", 0.1, 10.0)
    horizon = require_positive(horizon_years, "horizon_years", max_value=200.0)
    survived = math.exp(-((age / life) ** beta))
    survives_horizon = math.exp(-(((age + horizon) / life) ** beta))
    conditional = 1.0 - survives_horizon / survived if survived else 1.0
    annual_hazard = (beta / life) * (age / life) ** (beta - 1.0) if age else 0.0
    state = first_failure_state(
        (conditional > 0.20, "failure_likely"),
        (conditional > 0.05, "failure_credible"),
        (conditional > 0.01, "failure_possible"),
    )
    return state_result(
        state,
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
    state = first_failure_state(
        (correlation > 0.5, "common_cause_dominates"),
        (improvement < 2.0, "redundancy_weak"),
    )
    return state_result(
        state,
        system_failure_probability=round(system, 6),
        common_cause_share=round(common_cause / system, 4) if system else 0.0,
        improvement_factor=round(improvement, 2),
    )


def _binomial_survival(total: int, required: int, failure: float) -> float:
    """Probability at least the required count of lines survive."""
    survival = 1.0 - failure
    return sum(
        math.comb(total, sound) * survival**sound * failure ** (total - sound)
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
    if required > total:
        raise ValidationError("lines_required must not exceed girder_lines")
    failure = require_share(line_failure_probability, "line_failure_probability")
    system_survival = _binomial_survival(total, required, failure)
    spare = total - required
    if spare == 0:
        state = "fracture_critical_no_spare_line"
    elif spare == 1:
        state = "one_spare_line_only"
    else:
        state = "load_path_redundancy_present"
    return state_result(
        state,
        girder_lines=total,
        lines_required=required,
        spare_lines=spare,
        system_survival_probability=round(system_survival, 6),
        system_failure_probability=round(1.0 - system_survival, 6),
    )
