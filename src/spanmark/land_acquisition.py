"""Land acquisition: compulsory purchase for bridge schemes.

Approach embankments and compounds need land.
Compensation, severance, and inquiry risk state
acquisition cost and programme.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def compensation_estimate(
    *,
    land_area_m2: float,
    land_value_per_m2: float,
    severance_share: float = 0.0,
    disturbance_cost: float = 0.0,
) -> dict[str, Any]:
    """Compensation for acquired land with severance.

    Market value plus severance of retained land
    and disturbance states the settlement envelope.
    """
    require_positive_fields(land_area_m2=land_area_m2, land_value_per_m2=land_value_per_m2)
    require_nonnegative_fields(severance_share=severance_share, disturbance_cost=disturbance_cost)
    land_value = land_area_m2 * land_value_per_m2
    severance = land_value * severance_share
    total = land_value + severance + disturbance_cost
    if severance_share > 0.5:
        state = "severance_dominates_consider_whole_purchase"
    else:
        state = "compensation_estimated"
    return {
        "state": state,
        "land_value": round(land_value, 4),
        "severance": round(severance, 4),
        "total_compensation": round(total, 4),
    }


def inquiry_risk(
    *,
    objections: int,
    statutory_objectors: int,
    scheme_value: float,
) -> dict[str, Any]:
    """Public inquiry probability and delay exposure.

    Statutory objectors force inquiries; delay cost
    against scheme value states programme float.
    """
    require_positive_fields(scheme_value=scheme_value)
    from spanmark.errors import ValidationError

    if objections < 0 or statutory_objectors < 0:
        raise ValidationError("objection counts must not be negative")
    if statutory_objectors > 0:
        probability = 0.9
        delay_months = 12.0
    elif objections > 20:
        probability = 0.6
        delay_months = 9.0
    elif objections > 0:
        probability = 0.25
        delay_months = 6.0
    else:
        probability = 0.05
        delay_months = 3.0
    expected_delay = probability * delay_months
    state = "inquiry_likely_programme_float_needed" if probability > 0.5 else "inquiry_unlikely"
    return {
        "state": state,
        "inquiry_probability": probability,
        "expected_delay_months": round(expected_delay, 4),
    }
