"""Value engineering: function cost and alternatives.

Value engineering challenges cost without losing
function. Function worth against cost states
where redesign pays.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def value_index(
    *,
    function_worth: float,
    actual_cost: float,
) -> dict[str, Any]:
    """Value index of a design element.

    Worth is the cheapest way to deliver the
    function; index below one states redesign
    opportunity.
    """
    require_positive_fields(function_worth=function_worth, actual_cost=actual_cost)
    index = function_worth / actual_cost
    saving_potential = actual_cost - function_worth
    if index < 0.6:
        state = "value_poor_redesign_priority"
    elif index < 0.85:
        state = "value_moderate_review"
    else:
        state = "value_good"
    return {
        "state": state,
        "value_index": round(index, 4),
        "saving_potential": round(saving_potential, 4),
    }


def alternative_appraisal(
    *,
    capital_cost: float,
    annual_maintenance: float,
    design_life_years: float,
    discount_rate: float = 0.035,
    residual_value: float = 0.0,
) -> dict[str, Any]:
    """Whole-life cost of a design alternative.

    Capital plus discounted maintenance less
    residual states comparable option cost.
    """
    require_positive_fields(capital_cost=capital_cost, design_life_years=design_life_years)
    require_nonnegative_fields(
        annual_maintenance=annual_maintenance,
        residual_value=residual_value,
    )
    annuity_factor = (
        (1.0 - (1.0 + discount_rate) ** -design_life_years) / discount_rate
        if discount_rate
        else design_life_years
    )
    maintenance_pv = annual_maintenance * annuity_factor
    residual_pv = residual_value / (1.0 + discount_rate) ** design_life_years
    whole_life = capital_cost + maintenance_pv - residual_pv
    return {
        "state": "alternative_appraised",
        "whole_life_cost": round(whole_life, 4),
        "maintenance_present_value": round(maintenance_pv, 4),
    }
