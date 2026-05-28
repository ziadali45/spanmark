"""Tests for Weibull survival."""

from spanmark.survival_model import weibull_survival


def test_weibull_survival() -> None:
    result = weibull_survival(age_years=20.0, shape=2.0, scale_years=25.0)
    assert 0.0 < result["survival_probability"] < 1.0
    assert result["median_life_years"] > 0.0
    assert result["state"] == "wear_out_replacement_planning_pays"


def test_fit_weibull_moments() -> None:
    from spanmark.survival_model import fit_weibull_moments

    result = fit_weibull_moments(failure_ages_years=[18.0, 20.0, 22.0, 19.0, 21.0])
    assert result["mean_life_years"] == 20.0
    assert result["shape"] > 2.0
    assert result["samples"] == 5
