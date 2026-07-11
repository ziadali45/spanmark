"""Tests for concession management."""

from spanmark.concession_management import handback_condition, performance_deductions


def test_handback_condition() -> None:
    result = handback_condition(
        years_to_handback=10.0,
        current_condition_index=85.0,
        deterioration_per_year=2.0,
    )
    assert result["projected_index"] == 65.0
    assert result["shortfall"] == 5.0
    assert result["state"] == "handback_shortfall_rectify"


def test_performance_deductions() -> None:
    result = performance_deductions(
        failures=20,
        points_per_failure=5.0,
        deduction_per_point=1000.0,
        monthly_payment=500_000.0,
    )
    assert result["deduction"] == 100_000.0
    assert result["state"] == "deductions_capped_contract_failing"
