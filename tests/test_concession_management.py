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


def test_handback_bands() -> None:
    major = handback_condition(
        years_to_handback=10.0, current_condition_index=85.0, deterioration_per_year=3.0
    )
    assert major["projected_index"] == 55.0
    assert major["shortfall"] == 15.0
    assert major["state"] == "handback_shortfall_major_bond_required"
    adequate = handback_condition(
        years_to_handback=2.0, current_condition_index=85.0, deterioration_per_year=2.0
    )
    assert adequate["projected_index"] == 81.0
    assert adequate["shortfall"] == -11.0
    assert adequate["state"] == "handback_condition_adequate"


def test_deduction_bands() -> None:
    material = performance_deductions(
        failures=6, points_per_failure=5.0, deduction_per_point=1000.0, monthly_payment=500_000.0
    )
    assert material["deduction"] == 30_000.0
    assert material["deduction_share"] == 0.06
    assert material["state"] == "deductions_material"
    minor = performance_deductions(
        failures=1, points_per_failure=5.0, deduction_per_point=1000.0, monthly_payment=500_000.0
    )
    assert minor["deduction_share"] == 0.01
    assert minor["state"] == "deductions_minor"
