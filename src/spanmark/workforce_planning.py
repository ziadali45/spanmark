"""Workforce planning: inspector supply and skills.

Bridge inspection depends on scarce engineers.
Demand, attrition, and training pipeline state
capacity risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def inspector_demand(
    *,
    bridge_count: int,
    inspections_per_bridge_per_year: float,
    inspections_per_inspector_per_year: float = 150.0,
) -> dict[str, Any]:
    """Inspector full-time equivalents required.

    Stock size and inspection frequency state team
    size needed for statutory regime.
    """
    require_positive_fields(
        bridge_count=float(bridge_count),
        inspections_per_bridge_per_year=inspections_per_bridge_per_year,
        inspections_per_inspector_per_year=inspections_per_inspector_per_year,
    )
    total_inspections = bridge_count * inspections_per_bridge_per_year
    fte_required = total_inspections / inspections_per_inspector_per_year
    return {
        "state": "demand_quantified",
        "inspections_per_year": round(total_inspections, 4),
        "inspector_fte_required": round(fte_required, 4),
    }


def workforce_projection(
    *,
    current_staff: float,
    annual_attrition_share: float,
    annual_recruitment: float,
    years: int,
) -> dict[str, Any]:
    """Workforce size projection with attrition.

    Recruitment against attrition states whether
    capacity grows or shrinks over planning horizon.
    """
    require_positive_fields(current_staff=current_staff, years=float(years))
    require_nonnegative_fields(annual_recruitment=annual_recruitment)
    if not 0.0 <= annual_attrition_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("attrition share must be in [0, 1]")
    staff = current_staff
    for _ in range(years):
        staff = staff * (1.0 - annual_attrition_share) + annual_recruitment
    change_share = staff / current_staff - 1.0
    if change_share < -0.1:
        state = "workforce_shrinking_recruit_more"
    elif change_share > 0.1:
        state = "workforce_growing"
    else:
        state = "workforce_stable"
    return {
        "state": state,
        "projected_staff": round(staff, 4),
        "change_share": round(change_share, 4),
    }
