"""Concession management: handback and performance regime.

Private finance concessions hand bridges back after
decades. Handback condition and deduction regimes
state contract health.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def handback_condition(
    *,
    years_to_handback: float,
    current_condition_index: float,
    deterioration_per_year: float,
    required_index: float = 70.0,
) -> dict[str, Any]:
    """Projected condition at concession handback.

    Deterioration to handback against required
    index states rectification bond needed.
    """
    require_nonnegative_fields(
        years_to_handback=years_to_handback,
        deterioration_per_year=deterioration_per_year,
    )
    require_positive_fields(
        current_condition_index=current_condition_index,
        required_index=required_index,
    )
    projected = current_condition_index - deterioration_per_year * years_to_handback
    shortfall = required_index - projected
    if shortfall > 10.0:
        state = "handback_shortfall_major_bond_required"
    elif shortfall > 0.0:
        state = "handback_shortfall_rectify"
    else:
        state = "handback_condition_adequate"
    return {
        "state": state,
        "projected_index": round(projected, 4),
        "shortfall": round(shortfall, 4),
    }


def performance_deductions(
    *,
    failures: int,
    points_per_failure: float,
    deduction_per_point: float,
    monthly_payment: float,
) -> dict[str, Any]:
    """Monthly payment deductions from performance failures.

    Points regime converts failures to deductions
    capped at monthly payment share.
    """
    require_nonnegative_fields(failures=float(failures))
    require_positive_fields(
        points_per_failure=points_per_failure,
        deduction_per_point=deduction_per_point,
        monthly_payment=monthly_payment,
    )
    points = failures * points_per_failure
    deduction = min(points * deduction_per_point, monthly_payment * 0.2)
    deduction_share = deduction / monthly_payment
    if deduction_share >= 0.2:
        state = "deductions_capped_contract_failing"
    elif deduction_share > 0.05:
        state = "deductions_material"
    else:
        state = "deductions_minor"
    return {
        "state": state,
        "points": round(points, 4),
        "deduction": round(deduction, 4),
        "deduction_share": round(deduction_share, 4),
    }
