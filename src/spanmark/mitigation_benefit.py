"""Mitigation benefit: loss reduction against retrofit cost.

Seismic retrofit, scour protection, and barrier
upgrades buy down expected loss. Benefit-cost
ratio over remaining life states whether the
retrofit earns its closure.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def benefit_cost_ratio(
    *,
    annual_loss_before: float,
    annual_loss_after: float,
    retrofit_cost: float,
    remaining_life_years: float,
    discount_rate: float = 0.03,
) -> dict[str, Any]:
    """Present value of loss reduction over retrofit cost.

    Annual saving annuitised at the discount rate
    over remaining life; ratio above one means the
    retrofit pays in expectation.
    """
    require_nonnegative_fields(
        annual_loss_before=annual_loss_before,
        annual_loss_after=annual_loss_after,
    )
    require_positive_fields(
        retrofit_cost=retrofit_cost,
        remaining_life_years=remaining_life_years,
    )
    annual_saving = annual_loss_before - annual_loss_after
    if discount_rate > 0.0:
        annuity_factor = (1.0 - (1.0 + discount_rate) ** -remaining_life_years) / discount_rate
    else:
        annuity_factor = remaining_life_years
    present_value = annual_saving * annuity_factor
    ratio = present_value / retrofit_cost
    if ratio >= 2.0:
        state = "mitigation_strongly_justified"
    elif ratio >= 1.0:
        state = "mitigation_justified"
    else:
        state = "mitigation_not_justified_on_loss_alone"
    return {
        "state": state,
        "annual_saving": round(annual_saving, 4),
        "present_value_of_saving": round(present_value, 4),
        "benefit_cost_ratio": round(ratio, 4),
    }
