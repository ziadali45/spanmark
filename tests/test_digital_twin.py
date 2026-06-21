"""Tests for digital twin fidelity."""

from spanmark.digital_twin import sensor_network_cost, twin_fidelity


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
