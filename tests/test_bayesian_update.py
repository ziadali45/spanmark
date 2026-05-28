"""Tests for Bayesian defect updating."""

from spanmark.bayesian_update import posterior_defect_probability


def test_posterior_with_indication() -> None:
    result = posterior_defect_probability(
        prior_probability=0.1,
        detection_probability=0.9,
        false_call_probability=0.05,
        indication_found=True,
    )
    assert result["posterior_probability"] == 0.666667
    assert result["state"] == "defect_possible_monitor"


def test_posterior_clean() -> None:
    result = posterior_defect_probability(
        prior_probability=0.1,
        detection_probability=0.9,
        false_call_probability=0.05,
        indication_found=False,
    )
    assert result["posterior_probability"] < 0.1
    assert result["state"] == "defect_unlikely"
