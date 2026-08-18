"""Tests for training competence."""

import pytest

from spanmark.errors import ValidationError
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


def test_certification_coverage_bands() -> None:
    adequate = certification_coverage(total_staff=100, certified_staff=95)
    assert adequate["coverage_share"] == 0.95
    assert adequate["staff_shortfall"] == 0
    assert adequate["state"] == "certification_coverage_adequate"
    gap = certification_coverage(total_staff=100, certified_staff=80)
    assert gap["state"] == "certification_gap_training_plan"
    critical = certification_coverage(total_staff=100, certified_staff=60)
    assert critical["staff_shortfall"] == 30
    assert critical["state"] == "certification_gap_critical"
    with pytest.raises(ValidationError, match="certified cannot exceed"):
        certification_coverage(total_staff=100, certified_staff=101)


def test_expiry_profile_bands() -> None:
    tight = expiry_profile(
        certifications_expiring_12_months=108,
        total_certifications=300,
        renewal_capacity_per_month=10.0,
    )
    assert tight["monthly_renewal_demand"] == 9.0
    assert tight["capacity_utilisation"] == 0.9
    assert tight["state"] == "renewal_capacity_tight"
    adequate = expiry_profile(
        certifications_expiring_12_months=60,
        total_certifications=300,
        renewal_capacity_per_month=10.0,
    )
    assert adequate["capacity_utilisation"] == 0.5
    assert adequate["state"] == "renewal_capacity_adequate"
