"""Contaminated land: remediation and waste classification.

Bridge sites on former industrial land carry
contamination. Exceedance and waste class state
remediation and disposal cost.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def exceedance_assessment(
    *,
    measured_mg_per_kg: float,
    screening_value_mg_per_kg: float,
    hotspot_share: float = 0.0,
) -> dict[str, Any]:
    """Contaminant exceedance over screening values.

    Ratio to screening value states remediation
    need; hotspot share states excavation extent.
    """
    require_nonnegative_fields(measured_mg_per_kg=measured_mg_per_kg, hotspot_share=hotspot_share)
    require_positive_fields(screening_value_mg_per_kg=screening_value_mg_per_kg)
    ratio = measured_mg_per_kg / screening_value_mg_per_kg
    if ratio > 10.0:
        state = "gross_contamination_remediate"
    elif ratio > 1.0:
        state = "exceedance_risk_assessment_required"
    else:
        state = "below_screening_no_action"
    return {
        "state": state,
        "exceedance_ratio": round(ratio, 4),
        "hotspot_share": hotspot_share,
    }


def waste_classification(
    *,
    contaminant_share: float,
    leachate_mg_per_litre: float,
    volume_m3: float,
) -> dict[str, Any]:
    """Waste class and disposal route for excavated soil.

    Hazardous classification multiplies disposal
    cost; volume states lorry movements to licensed
    facilities.
    """
    require_positive_fields(volume_m3=volume_m3)
    require_nonnegative_fields(
        contaminant_share=contaminant_share,
        leachate_mg_per_litre=leachate_mg_per_litre,
    )
    if contaminant_share > 0.001 or leachate_mg_per_litre > 100.0:
        waste_class = "hazardous"
        rate_per_m3 = 250.0
    elif leachate_mg_per_litre > 10.0:
        waste_class = "non_hazardous"
        rate_per_m3 = 80.0
    else:
        waste_class = "inert"
        rate_per_m3 = 25.0
    if contaminant_share > 1.0:
        raise ValidationError("contaminant share must be in [0, 1]")
    return {
        "state": "waste_classified",
        "waste_class": waste_class,
        "disposal_cost": round(volume_m3 * rate_per_m3, 4),
    }
