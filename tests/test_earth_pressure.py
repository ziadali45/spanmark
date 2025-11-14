"""Earth pressure screening: active thrust and sliding."""

from __future__ import annotations

import pytest

from spanmark.earth_pressure import earth_pressure_assessment, surcharge_thrust
from spanmark.errors import ValidationError


def test_active_thrust_and_sliding() -> None:
    result = earth_pressure_assessment(
        wall_height_m=5.0,
        soil_unit_weight_kn_m3=18.0,
        friction_angle_deg=30.0,
        wall_weight_kn_m=200.0,
        base_friction_coefficient=0.5,
    )
    assert result["active_coefficient"] == 0.3333
    assert result["thrust_kn_m"] == 74.992
    assert result["sliding_safety"] == 1.3335
    assert result["state"] == "sliding_safety_thin"


def test_tall_wall_slides() -> None:
    result = earth_pressure_assessment(
        wall_height_m=8.0,
        soil_unit_weight_kn_m3=20.0,
        friction_angle_deg=25.0,
        wall_weight_kn_m=150.0,
        base_friction_coefficient=0.4,
    )
    assert result["thrust_kn_m"] == 259.776
    assert result["state"] == "wall_slides"


def test_angle_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        earth_pressure_assessment(
            wall_height_m=5.0,
            soil_unit_weight_kn_m3=18.0,
            friction_angle_deg=75.0,
            wall_weight_kn_m=200.0,
            base_friction_coefficient=0.5,
        )


def test_surcharge_thrust_workable() -> None:
    result = surcharge_thrust(
        wall_height_m=6.0,
        surcharge_kpa=20.0,
        friction_angle_deg=30.0,
        allowable_thrust_kn_m=60.0,
        wall_weight_kn_m=200.0,
        base_friction_coefficient=0.5,
    )
    assert result["active_coefficient"] == 0.3333
    assert result["surcharge_pressure_kpa"] == 6.667
    assert result["thrust_kn_m"] == 40.0
    assert result["overturning_moment_knm_m"] == 120.0
    assert result["thrust_utilisation"] == 0.6667
    assert result["sliding_safety"] == 2.5
    assert result["state"] == "surcharge_thrust_workable"


def test_surcharge_thrust_beyond_allowable() -> None:
    result = surcharge_thrust(
        wall_height_m=6.0,
        surcharge_kpa=40.0,
        friction_angle_deg=30.0,
        allowable_thrust_kn_m=60.0,
        wall_weight_kn_m=200.0,
        base_friction_coefficient=0.5,
    )
    assert result["thrust_kn_m"] == 80.0
    assert result["state"] == "surcharge_thrust_beyond_allowable"


def test_surcharge_thrust_validation() -> None:
    with pytest.raises(ValidationError):
        surcharge_thrust(
            wall_height_m=6.0,
            surcharge_kpa=20.0,
            friction_angle_deg=90.0,
            allowable_thrust_kn_m=60.0,
            wall_weight_kn_m=200.0,
            base_friction_coefficient=0.5,
        )
