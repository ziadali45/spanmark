"""Earth pressure screening: active thrust and sliding."""

from __future__ import annotations

import pytest

from spanmark.earth_pressure import earth_pressure_assessment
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
