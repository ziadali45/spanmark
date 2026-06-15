"""Utility diversion: services carried on bridges.

Gas, water, power, and fibre cross on structures
and constrain works. Diversion cost and outage
windows state programme impact.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def diversion_cost(
    *,
    utility_type: str,
    length_m: float,
    temporary_supply_weeks: float = 0.0,
) -> dict[str, Any]:
    """Diversion cost by utility type and length.

    High-pressure gas and trunk mains dominate
    diversion budgets; temporary supplies add weekly
    hire while permanent routes are built.
    """
    rates = {
        "fibre": 120.0,
        "electricity_lv": 250.0,
        "water": 400.0,
        "electricity_hv": 800.0,
        "gas_hp": 1500.0,
    }
    if utility_type not in rates:
        raise ValidationError(f"unknown utility type {utility_type}")
    require_positive_fields(length_m=length_m)
    require_nonnegative_fields(temporary_supply_weeks=temporary_supply_weeks)
    base_cost = rates[utility_type] * length_m
    temporary_cost = temporary_supply_weeks * 5000.0
    total = base_cost + temporary_cost
    if total > 500_000.0:
        state = "diversion_cost_major_budget_separately"
    elif total > 100_000.0:
        state = "diversion_cost_material"
    else:
        state = "diversion_cost_minor"
    return {
        "state": state,
        "diversion_cost": round(total, 4),
        "rate_per_m": rates[utility_type],
    }


def outage_window_fit(
    *,
    work_hours_required: float,
    outage_window_hours: float,
    contingency_share: float = 0.25,
) -> dict[str, Any]:
    """Whether utility work fits the outage window.

    Outages are booked months ahead; overrun means
    customers without supply or a second outage.
    """
    require_positive_fields(
        work_hours_required=work_hours_required,
        outage_window_hours=outage_window_hours,
    )
    require_nonnegative_fields(contingency_share=contingency_share)
    required_with_contingency = work_hours_required * (1.0 + contingency_share)
    margin = outage_window_hours - required_with_contingency
    if margin < 0.0:
        state = "outage_window_too_short"
    elif margin < 1.0:
        state = "outage_window_tight"
    else:
        state = "outage_window_adequate"
    return {
        "state": state,
        "required_with_contingency_hours": round(required_with_contingency, 4),
        "margin_hours": round(margin, 4),
    }
