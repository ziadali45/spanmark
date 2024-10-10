"""Concrete maturity and strength gain."""

from __future__ import annotations

import pytest

from spanmark import concrete


def test_maturity_and_equivalent_age() -> None:
    # 20 C for 24 h: 30 degree-hours per hour above datum.
    assert concrete.maturity_degree_hours(temperature_c=20.0, hours=24.0) == 720.0
    assert concrete.maturity_degree_hours(temperature_c=-15.0, hours=24.0) == 0.0
    assert concrete.equivalent_age_days(temperature_c=20.0, days=7.0) == 7.0
    assert concrete.equivalent_age_days(temperature_c=5.0, days=7.0) == pytest.approx(3.5)


def test_strength_ratio_curve() -> None:
    assert concrete.strength_ratio(equivalent_age_days_value=28.0) == 1.0
    # exp(0.25*(1-2)) at 7 days.
    ratio = concrete.strength_ratio(equivalent_age_days_value=7.0)
    assert ratio == pytest.approx(0.7788, abs=0.001)


def test_striking_assessment_cold_week() -> None:
    warm = concrete.striking_assessment(
        characteristic_strength_mpa=40.0,
        required_strength_mpa=25.0,
        temperature_c=20.0,
        days_cured=7.0,
    )
    assert warm["state"] == "ready"
    cold = concrete.striking_assessment(
        characteristic_strength_mpa=40.0,
        required_strength_mpa=28.0,
        temperature_c=5.0,
        days_cured=7.0,
    )
    assert cold["equivalent_age_days"] == 3.5
    assert cold["state"] == "not_ready"
