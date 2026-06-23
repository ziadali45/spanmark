"""Tests for load testing."""

from spanmark.load_testing import proof_load_ratio, vehicle_positioning


def test_proof_load_ratio() -> None:
    result = proof_load_ratio(
        test_load_kn=800.0,
        design_load_kn=1000.0,
        measured_deflection_mm=6.0,
        predicted_deflection_mm=10.0,
    )
    assert result["proof_load_ratio"] == 0.8
    assert result["state"] == "structure_stiffer_than_modelled_rating_conservative"


def test_test_vehicle_positioning() -> None:
    result = vehicle_positioning(
        axle_loads_kn=[100.0, 150.0, 150.0],
        target_moment_knm=3000.0,
        influence_ordinate_m=8.0,
    )
    assert result["achieved_moment_knm"] == 3200.0
    assert result["state"] == "target_moment_achieved"
