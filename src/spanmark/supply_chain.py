"""Supply chain: lead times and material availability.

Bearings, joints, and steel come through fragile
supply chains. Lead time and single-source risk
state procurement strategy.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def lead_time_risk(
    *,
    lead_time_weeks: float,
    programme_float_weeks: float,
    supplier_count: int,
) -> dict[str, Any]:
    """Procurement lead time against programme float.

    Long lead items ordered late delay erection;
    float margin states order urgency.
    """
    require_positive_fields(lead_time_weeks=lead_time_weeks, supplier_count=float(supplier_count))
    require_nonnegative_fields(programme_float_weeks=programme_float_weeks)
    margin = programme_float_weeks - lead_time_weeks
    single_source = supplier_count == 1
    if margin < 0.0:
        state = "lead_time_exceeds_float_order_now"
    elif single_source and lead_time_weeks > 20.0:
        state = "single_source_long_lead_risk"
    elif margin < 4.0:
        state = "lead_time_margin_tight"
    else:
        state = "procurement_comfortable"
    return {
        "state": state,
        "float_margin_weeks": round(margin, 4),
        "single_source": single_source,
    }


def material_price_escalation(
    *,
    base_cost: float,
    annual_escalation_share: float,
    years_to_purchase: float,
) -> dict[str, Any]:
    """Material cost escalation to purchase date.

    Steel and concrete inflation between estimate
    and order states contingency need.
    """
    require_positive_fields(base_cost=base_cost)
    require_nonnegative_fields(
        annual_escalation_share=annual_escalation_share,
        years_to_purchase=years_to_purchase,
    )
    escalated = base_cost * (1.0 + annual_escalation_share) ** years_to_purchase
    increase_share = escalated / base_cost - 1.0
    if increase_share > 0.25:
        state = "escalation_severe_early_purchase_consider"
    elif increase_share > 0.1:
        state = "escalation_material"
    else:
        state = "escalation_minor"
    return {
        "state": state,
        "escalated_cost": round(escalated, 4),
        "increase_share": round(increase_share, 4),
    }
