"""Tests for procurement strategy."""

from spanmark.procurement_strategy import contract_route, tender_evaluation


def test_contract_route() -> None:
    result = contract_route(
        scheme_value=80_000_000.0,
        design_complexity=0.5,
        ground_risk_share=0.3,
    )
    assert result["recommended_route"] == "early_contractor_involvement"


def test_tender_evaluation() -> None:
    result = tender_evaluation(price_score=80.0, quality_score=90.0)
    assert result["combined_score"] == 84.0
