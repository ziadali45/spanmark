"""Innovation adoption: new materials and methods.

Ultra-high performance concrete and digital
methods need evidence before adoption. Trial
results and payback state readiness.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def technology_readiness(
    *,
    trial_count: int,
    successful_trials: int,
    years_in_service: float,
    standard_published: bool,
) -> dict[str, Any]:
    """Readiness of an innovation for routine bridge use.

    Trial success, service history, and standards
    state adoption risk.
    """
    require_nonnegative_fields(
        trial_count=float(trial_count),
        successful_trials=float(successful_trials),
        years_in_service=years_in_service,
    )
    success_share = successful_trials / trial_count if trial_count else 0.0
    score = success_share * 0.5
    score += min(years_in_service / 10.0, 1.0) * 0.3
    score += 0.2 if standard_published else 0.0
    if score > 0.8:
        state = "ready_for_routine_adoption"
    elif score > 0.5:
        state = "adopt_with_monitoring"
    else:
        state = "trial_stage_only"
    return {
        "state": state,
        "readiness_score": round(score, 4),
        "trial_success_share": round(success_share, 4),
    }


def innovation_payback(
    *,
    adoption_cost: float,
    annual_saving: float,
    discount_rate: float = 0.035,
    horizon_years: float = 20.0,
) -> dict[str, Any]:
    """Payback period for adopting an innovation.

    Annual savings against adoption cost state
    business case strength.
    """
    require_positive_fields(adoption_cost=adoption_cost, annual_saving=annual_saving)
    require_nonnegative_fields(discount_rate=discount_rate, horizon_years=horizon_years)
    simple_payback = adoption_cost / annual_saving
    annuity = (
        (1.0 - (1.0 + discount_rate) ** -horizon_years) / discount_rate
        if discount_rate
        else horizon_years
    )
    net_present_value = annual_saving * annuity - adoption_cost
    if net_present_value > 0.0 and simple_payback < 5.0:
        state = "payback_strong_adopt"
    elif net_present_value > 0.0:
        state = "payback_positive_long_term"
    else:
        state = "payback_negative_defer"
    return {
        "state": state,
        "simple_payback_years": round(simple_payback, 4),
        "net_present_value": round(net_present_value, 4),
    }
