"""Tests for training competence."""

from spanmark.training_competence import certification_coverage, expiry_profile


def test_certification_coverage() -> None:
    result = certification_coverage(total_staff=100, certified_staff=80)
    assert result["coverage_share"] == 0.8
    assert result["staff_shortfall"] == 10


def test_expiry_profile() -> None:
    result = expiry_profile(
        certifications_expiring_12_months=120,
        total_certifications=300,
        renewal_capacity_per_month=8.0,
    )
    assert result["monthly_renewal_demand"] == 10.0
    assert result["state"] == "renewal_capacity_exceeded_lapses_expected"
