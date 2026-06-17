"""Tests for land acquisition."""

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
