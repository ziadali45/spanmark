"""Tests for procurement strategy."""

import pytest

from spanmark.errors import ValidationError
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


def test_contract_route_bands() -> None:
    complex_design = contract_route(
        scheme_value=10_000_000.0, design_complexity=0.9, ground_risk_share=0.2
    )
    assert complex_design["recommended_route"] == "early_contractor_involvement"
    ground = contract_route(scheme_value=10_000_000.0, design_complexity=0.3, ground_risk_share=0.8)
    assert ground["recommended_route"] == "design_and_build_with_ground_risk_share"
    small = contract_route(scheme_value=1_000_000.0, design_complexity=0.3, ground_risk_share=0.2)
    assert small["recommended_route"] == "framework_call_off"
    traditional = contract_route(
        scheme_value=10_000_000.0, design_complexity=0.3, ground_risk_share=0.2
    )
    assert traditional["recommended_route"] == "traditional_design_bid_build"
    with pytest.raises(ValidationError, match=r"scores must be in"):
        contract_route(scheme_value=10_000_000.0, design_complexity=1.5, ground_risk_share=0.2)


def test_tender_evaluation_weight_bounds() -> None:
    result = tender_evaluation(price_score=80.0, quality_score=90.0, price_weight=0.5)
    assert result["combined_score"] == 85.0
    assert result["price_weight"] == 0.5
    with pytest.raises(ValidationError, match=r"price weight must be in"):
        tender_evaluation(price_score=80.0, quality_score=90.0, price_weight=1.5)
