"""Stainless reinforcement: corrosion-proof bars where it pays.

Stainless rebar costs multiples of carbon steel
and lasts where chlorides destroy cover zones.
Whole-life comparison states where the premium
earns itself.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def whole_life_comparison(
    *,
    carbon_steel_cost: float,
    stainless_cost: float,
    carbon_repair_cost: float,
    repairs_avoided: int,
    discount_rate: float = 0.03,
    repair_interval_years: float = 25.0,
) -> dict[str, Any]:
    """Present cost of carbon steel with repairs vs stainless.

    Avoided repair campaigns, discounted, offset the
    stainless premium; ratio states whether the
    splash zone justifies the alloy.
    """
    require_positive_fields(
        carbon_steel_cost=carbon_steel_cost,
        stainless_cost=stainless_cost,
        repair_interval_years=repair_interval_years,
    )
    require_nonnegative_fields(carbon_repair_cost=carbon_repair_cost)
    from spanmark.errors import ValidationError

    if repairs_avoided < 0:
        raise ValidationError("repairs avoided must not be negative")
    avoided_present_value = sum(
        carbon_repair_cost / (1.0 + discount_rate) ** (repair_interval_years * (index + 1))
        for index in range(repairs_avoided)
    )
    premium = stainless_cost - carbon_steel_cost
    net_benefit = avoided_present_value - premium
    if net_benefit > 0.0:
        state = "stainless_premium_justified"
    else:
        state = "carbon_steel_cheaper_whole_life"
    return {
        "state": state,
        "premium": round(premium, 4),
        "avoided_repair_present_value": round(avoided_present_value, 4),
        "net_benefit": round(net_benefit, 4),
    }


def chloride_threshold_grade(
    *,
    exposure: str,
    cover_mm: float,
) -> dict[str, Any]:
    """Stainless grade selection by chloride exposure.

    Splash and tidal zones demand higher alloy than
    atmospheric exposure; grade states cost against
    pitting resistance.
    """
    require_positive_fields(cover_mm=cover_mm)
    grades = {
        "atmospheric": "1.4301",
        "splash": "1.4401",
        "tidal": "1.4462",
        "submerged": "1.4410",
    }
    from spanmark.errors import ValidationError

    if exposure not in grades:
        raise ValidationError(f"unknown exposure {exposure}")
    return {
        "state": "grade_selected",
        "exposure": exposure,
        "recommended_grade": grades[exposure],
        "cover_mm": cover_mm,
    }
