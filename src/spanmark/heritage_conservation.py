"""Heritage conservation: listed bridges and consent.

Historic bridges carry legal protection that
constrains intervention. Significance, condition,
and consent lead time state programme risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def consent_lead_time(
    *,
    listing_grade: str,
    intervention_scale: str,
) -> dict[str, Any]:
    """Consent lead time by listing grade and scale.

    Higher grades and major works take longer to
    consent; lead time states float the programme
    must carry.
    """
    base_weeks = {"grade_i": 26.0, "grade_ii_star": 20.0, "grade_ii": 12.0, "unlisted": 0.0}
    scale_factor = {"repair": 0.5, "strengthening": 1.0, "widening": 1.5, "demolition": 2.5}
    if listing_grade not in base_weeks:
        raise ValidationError(f"unknown listing grade {listing_grade}")
    if intervention_scale not in scale_factor:
        raise ValidationError(f"unknown intervention scale {intervention_scale}")
    lead_weeks = base_weeks[listing_grade] * scale_factor[intervention_scale]
    if lead_weeks > 40.0:
        state = "consent_critical_path_start_early"
    elif lead_weeks > 12.0:
        state = "consent_float_required"
    else:
        state = "consent_straightforward"
    return {
        "state": state,
        "consent_lead_weeks": round(lead_weeks, 4),
    }


def fabric_loss_assessment(
    *,
    original_fabric_share: float,
    fabric_to_replace_share: float,
    significance_weight: float = 1.0,
) -> dict[str, Any]:
    """Heritage impact of replacing original fabric.

    Replacing significant original fabric erodes
    authenticity; weighted loss states consent
    difficulty.
    """
    require_positive_fields(significance_weight=significance_weight)
    if not 0.0 <= original_fabric_share <= 1.0:
        raise ValidationError("original fabric share must be in [0, 1]")
    require_nonnegative_fields(fabric_to_replace_share=fabric_to_replace_share)
    weighted_loss = fabric_to_replace_share * significance_weight
    remaining_original = original_fabric_share - fabric_to_replace_share
    if weighted_loss > 0.3:
        state = "fabric_loss_major_justification_required"
    elif weighted_loss > 0.1:
        state = "fabric_loss_material_mitigate"
    else:
        state = "fabric_loss_minor"
    return {
        "state": state,
        "weighted_fabric_loss": round(weighted_loss, 4),
        "remaining_original_share": round(remaining_original, 4),
    }
