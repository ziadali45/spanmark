"""Insurance risk: premiums, deductibles, and catastrophe.

Bridge owners insure against collapse, collision,
and flood. Expected loss and premium loading state
insurance value.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def premium_assessment(
    *,
    asset_value: float,
    annual_loss_probability: float,
    loss_severity_share: float,
    loading_factor: float = 1.4,
) -> dict[str, Any]:
    """Fair premium from expected loss with loading.

    Probability times severity times value states
    expected loss; loading covers insurer costs.
    """
    require_positive_fields(asset_value=asset_value, loading_factor=loading_factor)
    for value in (annual_loss_probability, loss_severity_share):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("shares must be in [0, 1]")
    expected_loss = asset_value * annual_loss_probability * loss_severity_share
    premium = expected_loss * loading_factor
    premium_rate = premium / asset_value
    if premium_rate > 0.01:
        state = "premium_high_consider_self_insurance"
    elif premium_rate > 0.003:
        state = "premium_material"
    else:
        state = "premium_modest"
    return {
        "state": state,
        "expected_annual_loss": round(expected_loss, 4),
        "fair_premium": round(premium, 4),
        "premium_rate": round(premium_rate, 6),
    }


def deductible_optimisation(
    *,
    claim_frequency_per_year: float,
    average_claim: float,
    deductible: float,
    premium_saving_per_deductible: float = 0.8,
) -> dict[str, Any]:
    """Whether higher deductible saves money overall.

    Retained small claims against premium saving
    states optimal deductible direction.
    """
    require_nonnegative_fields(
        claim_frequency_per_year=claim_frequency_per_year,
        deductible=deductible,
    )
    require_positive_fields(average_claim=average_claim)
    retained_per_claim = min(deductible, average_claim)
    annual_retained = claim_frequency_per_year * retained_per_claim
    premium_saving = deductible * premium_saving_per_deductible * claim_frequency_per_year
    net_benefit = premium_saving - annual_retained
    state = "deductible_increase_pays" if net_benefit > 0.0 else "keep_lower_deductible"
    return {
        "state": state,
        "annual_retained_losses": round(annual_retained, 4),
        "premium_saving": round(premium_saving, 4),
        "net_benefit": round(net_benefit, 4),
    }
