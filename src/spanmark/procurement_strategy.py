"""Procurement strategy: contract form and risk allocation.

Design-and-build, early contractor involvement,
and traditional forms allocate risk differently.
Scheme value and complexity state the route.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def contract_route(
    *,
    scheme_value: float,
    design_complexity: float,
    ground_risk_share: float,
) -> dict[str, Any]:
    """Recommended procurement route by value and risk.

    Complex ground risk suits early contractor
    involvement; simple repeatable work suits
    framework call-off.
    """
    require_positive_fields(scheme_value=scheme_value)
    for value in (design_complexity, ground_risk_share):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("scores must be in [0, 1]")
    if scheme_value > 50_000_000.0 or design_complexity > 0.7:
        route = "early_contractor_involvement"
    elif ground_risk_share > 0.5:
        route = "design_and_build_with_ground_risk_share"
    elif scheme_value < 2_000_000.0:
        route = "framework_call_off"
    else:
        route = "traditional_design_bid_build"
    return {
        "state": "route_recommended",
        "recommended_route": route,
    }


def tender_evaluation(
    *,
    price_score: float,
    quality_score: float,
    price_weight: float = 0.6,
) -> dict[str, Any]:
    """Weighted tender score from price and quality.

    Price weight states how much quality the buyer
    will pay for; combined score ranks bids.
    """
    require_nonnegative_fields(price_score=price_score, quality_score=quality_score)
    if not 0.0 <= price_weight <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("price weight must be in [0, 1]")
    combined = price_weight * price_score + (1.0 - price_weight) * quality_score
    return {
        "state": "tender_scored",
        "combined_score": round(combined, 4),
        "price_weight": price_weight,
    }
