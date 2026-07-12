"""Legal liability: duty, claims, and limitation.

Bridge failures bring claims decades later.
Limitation periods and claim exposure state legal
risk management.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def claim_exposure(
    *,
    incidents_per_year: float,
    average_settlement: float,
    defence_cost_share: float = 0.3,
    success_share: float = 0.6,
) -> dict[str, Any]:
    """Annual legal claim exposure for bridge incidents.

    Incident rate times settlement and success share
    states expected liability cost.
    """
    require_nonnegative_fields(incidents_per_year=incidents_per_year)
    require_positive_fields(average_settlement=average_settlement)
    for value in (defence_cost_share, success_share):
        if not 0.0 <= value <= 1.0:
            from spanmark.errors import ValidationError

            raise ValidationError("shares must be in [0, 1]")
    settlements = incidents_per_year * success_share * average_settlement
    defence = incidents_per_year * average_settlement * defence_cost_share
    total = settlements + defence
    return {
        "state": "exposure_quantified",
        "expected_settlements": round(settlements, 4),
        "defence_costs": round(defence, 4),
        "total_annual_exposure": round(total, 4),
    }


def limitation_deadline(
    *,
    completion_year: int,
    current_year: int,
    limitation_years: int = 12,
) -> dict[str, Any]:
    """Limitation period status for construction claims.

    Years since completion against limitation states
    whether latent defect claims remain live.
    """
    require_positive_fields(
        completion_year=float(completion_year),
        current_year=float(current_year),
        limitation_years=float(limitation_years),
    )
    elapsed = current_year - completion_year
    remaining = limitation_years - elapsed
    if remaining < 0:
        state = "limitation_expired"
    elif remaining <= 2:
        state = "limitation_approaching_preserve_evidence"
    else:
        state = "limitation_live"
    return {
        "state": state,
        "years_elapsed": elapsed,
        "years_remaining": remaining,
    }
