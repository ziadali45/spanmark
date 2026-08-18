"""Tests for digital twin fidelity."""

import pytest

from spanmark.digital_twin import sensor_network_cost, twin_fidelity
from spanmark.errors import ValidationError


def test_twin_fidelity() -> None:
    result = twin_fidelity(
        sensor_coverage_share=0.9,
        model_error_share=0.1,
        data_age_hours=0.0,
    )
    assert result["fidelity_score"] == 0.81
    assert result["state"] == "twin_decision_grade"


def test_sensor_network_cost() -> None:
    result = sensor_network_cost(
        sensor_count=100,
        unit_cost=500.0,
        annual_data_cost_per_sensor=100.0,
    )
    assert result["whole_life_cost"] == 150_000.0


def test_twin_fidelity_bands() -> None:
    indicative = twin_fidelity(sensor_coverage_share=0.6, model_error_share=0.1, data_age_hours=0.0)
    assert indicative["fidelity_score"] == 0.54
    assert indicative["state"] == "twin_indicative_only"
    untrustworthy = twin_fidelity(
        sensor_coverage_share=0.3, model_error_share=0.5, data_age_hours=24.0
    )
    assert untrustworthy["fidelity_score"] == 0.075
    assert untrustworthy["state"] == "twin_not_trustworthy"
    with pytest.raises(ValidationError, match=r"shares must be in"):
        twin_fidelity(sensor_coverage_share=1.5, model_error_share=0.1, data_age_hours=0.0)
