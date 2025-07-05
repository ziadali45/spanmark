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
    first_failure_state,
    require_finite_range,
    require_positive,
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
    single = require_finite_range(
        single_path_failure_probability, "single_path_failure_probability", 0.0, 1.0
    )
    count = require_finite_range(float(paths), "paths", 1.0, 10.0)
    correlation = require_finite_range(correlation_share, "correlation_share", 0.0, 1.0)
    common_cause = single * correlation
    independent = (single * (1.0 - correlation)) ** int(count)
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
