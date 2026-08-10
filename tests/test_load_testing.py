"""Tests for load testing."""

import pytest

from spanmark.errors import ValidationError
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


def test_proof_load_bands() -> None:
    flexible = proof_load_ratio(
        test_load_kn=800.0,
        design_load_kn=1000.0,
        measured_deflection_mm=14.0,
        predicted_deflection_mm=10.0,
    )
    assert flexible["deflection_calibration"] == 1.4
    assert flexible["state"] == "structure_more_flexible_than_modelled"
    calibrated = proof_load_ratio(
        test_load_kn=800.0,
        design_load_kn=1000.0,
        measured_deflection_mm=9.0,
        predicted_deflection_mm=10.0,
    )
    assert calibrated["deflection_calibration"] == 0.9
    assert calibrated["state"] == "model_calibrated"


def test_vehicle_positioning_bands() -> None:
    close = vehicle_positioning(
        axle_loads_kn=[100.0, 150.0], target_moment_knm=2200.0, influence_ordinate_m=8.0
    )
    assert close["achieved_moment_knm"] == 2000.0
    assert close["moment_ratio"] == 0.9091
    assert close["state"] == "moment_close_add_ballast"
    shortfall = vehicle_positioning(
        axle_loads_kn=[100.0, 150.0], target_moment_knm=4000.0, influence_ordinate_m=8.0
    )
    assert shortfall["moment_ratio"] == 0.5
    assert shortfall["state"] == "moment_shortfall_reposition"
    with pytest.raises(ValidationError, match="at least one axle"):
        vehicle_positioning(axle_loads_kn=[], target_moment_knm=1000.0, influence_ordinate_m=8.0)
