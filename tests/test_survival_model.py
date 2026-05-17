"""Tests for Weibull survival."""

from spanmark.survival_model import weibull_survival


def test_weibull_survival() -> None:
    result = weibull_survival(age_years=20.0, shape=2.0, scale_years=25.0)
    assert 0.0 < result["survival_probability"] < 1.0
    assert result["median_life_years"] > 0.0
    assert result["state"] == "wear_out_replacement_planning_pays"
