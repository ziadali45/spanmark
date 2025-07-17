"""Reliability: Weibull failure and redundancy benefit."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.reliability import (
    girder_line_survival,
    redundancy_benefit,
    weibull_failure_probability,
)


def test_conditional_failure_probability() -> None:
    result = weibull_failure_probability(
        age_years=60.0,
        characteristic_life_years=100.0,
        shape=2.0,
        horizon_years=10.0,
    )
    assert result["survival_to_date"] == 0.6977
    assert result["failure_probability"] == 0.1219
    assert result["annual_hazard"] == 0.012
    assert result["state"] == "failure_credible"


def test_redundancy_with_correlation() -> None:
    result = redundancy_benefit(
        single_path_failure_probability=0.01,
        paths=2,
        correlation_share=0.2,
    )
    assert result["system_failure_probability"] == 0.002064
    assert result["improvement_factor"] == 4.85


def test_independent_paths_multiply() -> None:
    result = redundancy_benefit(
        single_path_failure_probability=0.01,
        paths=2,
        correlation_share=0.0,
    )
    assert result["system_failure_probability"] == 0.0001
    assert result["improvement_factor"] == 100.0


def test_girder_lines_tolerate_two_losses() -> None:
    result = girder_line_survival(
        girder_lines=5,
        lines_required=3,
        line_failure_probability=0.1,
    )
    assert result["spare_lines"] == 2
    assert result["system_survival_probability"] == 0.99144
    assert result["system_failure_probability"] == 0.00856
    assert result["state"] == "load_path_redundancy_present"


def test_two_girder_bridge_is_fracture_critical() -> None:
    result = girder_line_survival(
        girder_lines=2,
        lines_required=2,
        line_failure_probability=0.1,
    )
    assert result["system_survival_probability"] == 0.81
    assert result["state"] == "fracture_critical_no_spare_line"
    with pytest.raises(ValidationError):
        girder_line_survival(
            girder_lines=2,
            lines_required=3,
            line_failure_probability=0.1,
        )


def test_probability_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        redundancy_benefit(
            single_path_failure_probability=1.5,
            paths=2,
            correlation_share=0.0,
        )
