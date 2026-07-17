"""Business continuity: recovery from bridge loss.

Loss of a strategic crossing disrupts regions.
Recovery time and alternative capacity state
resilience planning.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def alternative_capacity(
    *,
    normal_demand_vehicles_per_day: float,
    alternative_capacity_vehicles_per_day: float,
    ferry_capacity_vehicles_per_day: float = 0.0,
) -> dict[str, Any]:
    """Alternative route capacity if bridge closes.

    Detour plus ferry capacity against demand states
    unmet trips during outage.
    """
    require_positive_fields(normal_demand_vehicles_per_day=normal_demand_vehicles_per_day)
    require_nonnegative_fields(
        alternative_capacity_vehicles_per_day=alternative_capacity_vehicles_per_day,
        ferry_capacity_vehicles_per_day=ferry_capacity_vehicles_per_day,
    )
    total_alternative = alternative_capacity_vehicles_per_day + ferry_capacity_vehicles_per_day
    coverage = total_alternative / normal_demand_vehicles_per_day
    unmet = max(normal_demand_vehicles_per_day - total_alternative, 0.0)
    if coverage >= 1.0:
        state = "alternative_capacity_sufficient"
    elif coverage >= 0.7:
        state = "alternative_capacity_tight_demand_management"
    else:
        state = "alternative_capacity_insufficient_major_disruption"
    return {
        "state": state,
        "coverage_share": round(coverage, 4),
        "unmet_vehicles_per_day": round(unmet, 4),
    }


def recovery_timeline(
    *,
    damage_severity: str,
    temporary_crossing_weeks: float,
) -> dict[str, Any]:
    """Recovery timeline by damage severity.

    Temporary crossing then permanent repair states
    disruption duration for planning.
    """
    permanent_weeks = {
        "minor": 4.0,
        "moderate": 26.0,
        "major": 104.0,
        "collapse": 260.0,
    }
    from spanmark.errors import ValidationError

    if damage_severity not in permanent_weeks:
        raise ValidationError(f"unknown severity {damage_severity}")
    require_nonnegative_fields(temporary_crossing_weeks=temporary_crossing_weeks)
    permanent = permanent_weeks[damage_severity]
    return {
        "state": "recovery_planned",
        "temporary_crossing_weeks": temporary_crossing_weeks,
        "permanent_repair_weeks": permanent,
        "total_disruption_years": round(permanent / 52.0, 4),
    }
