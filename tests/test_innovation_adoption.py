"""Tests for innovation adoption."""

from spanmark.innovation_adoption import innovation_payback, technology_readiness


def test_technology_readiness() -> None:
    result = technology_readiness(
        trial_count=10,
        successful_trials=9,
        years_in_service=10.0,
        standard_published=True,
    )
    assert result["readiness_score"] == 0.95
    assert result["state"] == "ready_for_routine_adoption"


def test_innovation_payback() -> None:
    result = innovation_payback(adoption_cost=100_000.0, annual_saving=40_000.0)
    assert result["simple_payback_years"] == 2.5
    assert result["state"] == "payback_strong_adopt"
