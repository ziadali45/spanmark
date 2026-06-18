"""Tests for value engineering."""

from spanmark.value_engineering import alternative_appraisal, value_index


def test_value_index() -> None:
    result = value_index(function_worth=60.0, actual_cost=100.0)
    assert result["value_index"] == 0.6
    assert result["saving_potential"] == 40.0


def test_alternative_appraisal() -> None:
    result = alternative_appraisal(
        capital_cost=1000.0,
        annual_maintenance=10.0,
        design_life_years=10.0,
        discount_rate=0.0,
    )
    assert result["whole_life_cost"] == 1100.0
