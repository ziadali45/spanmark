"""Tests for mitigation benefit-cost."""

from spanmark.mitigation_benefit import benefit_cost_ratio


def test_benefit_cost_ratio() -> None:
    result = benefit_cost_ratio(
        annual_loss_before=100_000.0,
        annual_loss_after=20_000.0,
        retrofit_cost=1_000_000.0,
        remaining_life_years=30.0,
        discount_rate=0.0,
    )
    assert result["annual_saving"] == 80_000.0
    assert result["benefit_cost_ratio"] == 2.4
    assert result["state"] == "mitigation_strongly_justified"
