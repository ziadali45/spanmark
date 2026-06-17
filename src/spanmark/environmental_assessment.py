"""Environmental assessment: screening and mitigation.

Bridge schemes trigger assessment by size and
sensitivity. Screening, protected species, and
mitigation ratios state consent path.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def screening_decision(
    *,
    deck_area_m2: float,
    in_protected_area: bool,
    watercourse_crossing: bool,
) -> dict[str, Any]:
    """Whether full environmental assessment is required.

    Large decks, protected areas, and watercourse
    crossings trigger assessment; small like-for-like
    repairs usually screen out.
    """
    require_positive_fields(deck_area_m2=deck_area_m2)
    triggers = []
    if deck_area_m2 > 1000.0:
        triggers.append("deck_area_over_1000m2")
    if in_protected_area:
        triggers.append("protected_area")
    if watercourse_crossing:
        triggers.append("watercourse_crossing")
    if len(triggers) >= 2:
        state = "full_assessment_required"
    elif triggers:
        state = "screening_opinion_advised"
    else:
        state = "screened_out"
    return {
        "state": state,
        "triggers": triggers,
    }


def habitat_compensation(
    *,
    habitat_lost_ha: float,
    habitat_quality: float,
    compensation_ratio: float = 1.1,
) -> dict[str, Any]:
    """Compensation habitat area for net gain.

    Quality-weighted loss times the gain ratio
    states land needed for biodiversity net gain.
    """
    require_nonnegative_fields(habitat_lost_ha=habitat_lost_ha)
    require_positive_fields(habitat_quality=habitat_quality, compensation_ratio=compensation_ratio)
    units_lost = habitat_lost_ha * habitat_quality
    area_required = units_lost * compensation_ratio / habitat_quality
    if area_required > 5.0:
        state = "compensation_land_major_secure_early"
    elif area_required > 1.0:
        state = "compensation_land_material"
    else:
        state = "compensation_land_minor"
    return {
        "state": state,
        "biodiversity_units_lost": round(units_lost, 4),
        "compensation_area_ha": round(area_required, 4),
    }
