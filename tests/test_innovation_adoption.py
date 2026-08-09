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


def test_technology_readiness_bands() -> None:
    monitoring = technology_readiness(
        trial_count=10, successful_trials=8, years_in_service=5.0, standard_published=False
    )
    assert monitoring["readiness_score"] == 0.55
    assert monitoring["trial_success_share"] == 0.8
    assert monitoring["state"] == "adopt_with_monitoring"
    trial = technology_readiness(
        trial_count=10, successful_trials=2, years_in_service=1.0, standard_published=False
    )
    assert trial["readiness_score"] == 0.13
    assert trial["state"] == "trial_stage_only"


def test_innovation_payback_bands() -> None:
    long_term = innovation_payback(adoption_cost=500_000.0, annual_saving=40_000.0)
    assert long_term["simple_payback_years"] == 12.5
    assert long_term["net_present_value"] > 0.0
    assert long_term["state"] == "payback_positive_long_term"
    negative = innovation_payback(adoption_cost=1_000_000.0, annual_saving=10_000.0)
    assert negative["simple_payback_years"] == 100.0
    assert negative["net_present_value"] < 0.0
    assert negative["state"] == "payback_negative_defer"
