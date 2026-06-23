"""Load testing: proof loading and diagnostic tests.

Load tests verify capacity calculations against
real response. Test load ratio and measured
deflection state rating confidence.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def proof_load_ratio(
    *,
    test_load_kn: float,
    design_load_kn: float,
    measured_deflection_mm: float,
    predicted_deflection_mm: float,
) -> dict[str, Any]:
    """Proof load level and model calibration.

    Measured against predicted deflection calibrates
    the assessment model; proof ratio states how
    much capacity was demonstrated.
    """
    require_positive_fields(
        test_load_kn=test_load_kn,
        design_load_kn=design_load_kn,
        measured_deflection_mm=measured_deflection_mm,
        predicted_deflection_mm=predicted_deflection_mm,
    )
    proof_ratio = test_load_kn / design_load_kn
    calibration = measured_deflection_mm / predicted_deflection_mm
    if calibration > 1.3:
        state = "structure_more_flexible_than_modelled"
    elif calibration < 0.7:
        state = "structure_stiffer_than_modelled_rating_conservative"
    else:
        state = "model_calibrated"
    return {
        "state": state,
        "proof_load_ratio": round(proof_ratio, 4),
        "deflection_calibration": round(calibration, 4),
    }


def vehicle_positioning(
    *,
    axle_loads_kn: list[float],
    target_moment_knm: float,
    influence_ordinate_m: float,
) -> dict[str, Any]:
    """Test vehicle weight needed for target moment.

    Axle loads times influence ordinate state
    achieved moment; shortfall means more ballast
    or repositioning.
    """
    require_positive_fields(
        target_moment_knm=target_moment_knm,
        influence_ordinate_m=influence_ordinate_m,
    )
    from spanmark.errors import ValidationError

    if not axle_loads_kn:
        raise ValidationError("at least one axle is required")
    total_load = sum(axle_loads_kn)
    achieved_moment = total_load * influence_ordinate_m
    ratio = achieved_moment / target_moment_knm
    if ratio >= 1.0:
        state = "target_moment_achieved"
    elif ratio > 0.8:
        state = "moment_close_add_ballast"
    else:
        state = "moment_shortfall_reposition"
    return {
        "state": state,
        "total_test_load_kn": round(total_load, 4),
        "achieved_moment_knm": round(achieved_moment, 4),
        "moment_ratio": round(ratio, 4),
    }
