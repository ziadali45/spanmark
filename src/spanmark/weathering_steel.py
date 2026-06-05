"""Weathering steel: patina protection and its limits.

Corten forms a protective rust layer in suitable
environments and keeps corroding in marine or
de-icing salt exposure. Suitability screening
states where unpainted steel is honest.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def patina_suitability(
    *,
    chloride_deposition_mg_m2_day: float,
    time_of_wetness_share: float,
    sheltered_share: float = 0.0,
) -> dict[str, Any]:
    """Whether weathering steel patina will stabilise.

    High chlorides and long wetness prevent stable
    patina; sheltered faces that never wash collect
    salt and corrode faster than exposed ones.
    """
    require_nonnegative_fields(chloride_deposition_mg_m2_day=chloride_deposition_mg_m2_day)
    if not 0.0 <= time_of_wetness_share <= 1.0 or not 0.0 <= sheltered_share <= 1.0:
        raise ValidationError("shares must be in [0, 1]")
    risk_score = (
        chloride_deposition_mg_m2_day / 60.0 + time_of_wetness_share + 0.5 * sheltered_share
    )
    if risk_score > 2.0:
        state = "weathering_steel_unsuitable_paint_it"
    elif risk_score > 1.2:
        state = "weathering_steel_marginal_detail_carefully"
    else:
        state = "weathering_steel_suitable"
    return {
        "state": state,
        "risk_score": round(risk_score, 4),
    }


def section_loss_allowance(
    *,
    corrosion_rate_um_per_year: float,
    design_life_years: float,
    plate_thickness_mm: float,
) -> dict[str, Any]:
    """Sacrificial thickness consumed over design life.

    Weathering steel design adds corrosion allowance
    to plate thickness; share consumed states
    whether the allowance was honest.
    """
    require_positive_fields(
        corrosion_rate_um_per_year=corrosion_rate_um_per_year,
        design_life_years=design_life_years,
        plate_thickness_mm=plate_thickness_mm,
    )
    loss_mm = corrosion_rate_um_per_year * design_life_years / 1000.0
    share = loss_mm / plate_thickness_mm
    if share > 0.25:
        state = "corrosion_allowance_dominates_plate"
    elif share > 0.1:
        state = "corrosion_allowance_material"
    else:
        state = "corrosion_allowance_minor"
    return {
        "state": state,
        "section_loss_mm": round(loss_mm, 4),
        "thickness_share_consumed": round(share, 4),
    }
