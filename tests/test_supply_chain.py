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


def test_lead_time_risk_bands() -> None:
    single = lead_time_risk(lead_time_weeks=25.0, programme_float_weeks=30.0, supplier_count=1)
    assert single["float_margin_weeks"] == 5.0
    assert single["single_source"] is True
    assert single["state"] == "single_source_long_lead_risk"
    tight = lead_time_risk(lead_time_weeks=18.0, programme_float_weeks=20.0, supplier_count=3)
    assert tight["float_margin_weeks"] == 2.0
    assert tight["state"] == "lead_time_margin_tight"
    comfortable = lead_time_risk(lead_time_weeks=10.0, programme_float_weeks=30.0, supplier_count=3)
    assert comfortable["float_margin_weeks"] == 20.0
    assert comfortable["single_source"] is False
    assert comfortable["state"] == "procurement_comfortable"


def test_material_price_escalation_bands() -> None:
    severe = material_price_escalation(
        base_cost=1000.0, annual_escalation_share=0.2, years_to_purchase=2.0
    )
    assert severe["escalated_cost"] == 1440.0
    assert severe["increase_share"] == 0.44
    assert severe["state"] == "escalation_severe_early_purchase_consider"
    minor = material_price_escalation(
        base_cost=1000.0, annual_escalation_share=0.05, years_to_purchase=1.0
    )
    assert minor["escalated_cost"] == 1050.0
    assert minor["state"] == "escalation_minor"
