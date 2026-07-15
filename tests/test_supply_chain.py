"""Tests for supply chain risk."""

from spanmark.supply_chain import lead_time_risk, material_price_escalation


def test_lead_time_risk() -> None:
    result = lead_time_risk(
        lead_time_weeks=30.0,
        programme_float_weeks=20.0,
        supplier_count=2,
    )
    assert result["float_margin_weeks"] == -10.0
    assert result["state"] == "lead_time_exceeds_float_order_now"


def test_material_price_escalation() -> None:
    result = material_price_escalation(
        base_cost=1000.0,
        annual_escalation_share=0.1,
        years_to_purchase=2.0,
    )
    assert result["escalated_cost"] == 1210.0
    assert result["increase_share"] == 0.21
