"""Tests for land acquisition."""

import pytest

from spanmark.errors import ValidationError
from spanmark.land_acquisition import compensation_estimate, inquiry_risk


def test_compensation_estimate() -> None:
    result = compensation_estimate(
        land_area_m2=2000.0,
        land_value_per_m2=50.0,
        severance_share=0.2,
        disturbance_cost=10_000.0,
    )
    assert result["total_compensation"] == 130_000.0


def test_inquiry_risk() -> None:
    result = inquiry_risk(objections=5, statutory_objectors=1, scheme_value=1e7)
    assert result["inquiry_probability"] == 0.9
    assert result["expected_delay_months"] == 10.8


def test_compensation_severance_dominates() -> None:
    result = compensation_estimate(land_area_m2=1000.0, land_value_per_m2=50.0, severance_share=0.8)
    assert result["state"] == "severance_dominates_consider_whole_purchase"
    assert result["severance"] == 40_000.0
    assert result["total_compensation"] == 90_000.0


def test_inquiry_risk_bands() -> None:
    many = inquiry_risk(objections=30, statutory_objectors=0, scheme_value=1e7)
    assert many["inquiry_probability"] == 0.6
    assert many["expected_delay_months"] == 5.4
    assert many["state"] == "inquiry_likely_programme_float_needed"
    few = inquiry_risk(objections=3, statutory_objectors=0, scheme_value=1e7)
    assert few["inquiry_probability"] == 0.25
    assert few["expected_delay_months"] == 1.5
    assert few["state"] == "inquiry_unlikely"
    none = inquiry_risk(objections=0, statutory_objectors=0, scheme_value=1e7)
    assert none["inquiry_probability"] == 0.05
    assert none["expected_delay_months"] == 0.15
    with pytest.raises(ValidationError, match="must not be negative"):
        inquiry_risk(objections=-1, statutory_objectors=0, scheme_value=1e7)
