"""Tests for insurance risk."""

from spanmark.insurance_risk import deductible_optimisation, premium_assessment


def test_premium_assessment() -> None:
    result = premium_assessment(
        asset_value=100_000_000.0,
        annual_loss_probability=0.001,
        loss_severity_share=0.5,
    )
    assert result["expected_annual_loss"] == 50_000.0
    assert result["fair_premium"] == 70_000.0


def test_deductible_optimisation() -> None:
    result = deductible_optimisation(
        claim_frequency_per_year=2.0,
        average_claim=50_000.0,
        deductible=10_000.0,
    )
    assert result["annual_retained_losses"] == 20_000.0
    assert result["state"] == "keep_lower_deductible"
