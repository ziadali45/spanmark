"""Retaining wall earth pressure screening."""

from __future__ import annotations

import pytest

from spanmark import retaining


def test_active_coefficient_and_thrust() -> None:
    assert retaining.active_earth_pressure_coefficient(friction_angle_deg=30.0) == pytest.approx(
        0.3333, abs=0.001
    )
    thrust = retaining.earth_thrust_kn_per_m(
        wall_height_m=6.0, soil_unit_weight_kn_m3=19.0, friction_angle_deg=30.0
    )
    # 0.5 * 1/3 * 19 * 36 = 114 kN/m.
    assert thrust == pytest.approx(114.0, abs=0.5)


def test_wall_stability_states() -> None:
    sound = retaining.wall_stability_assessment(
        wall_height_m=6.0,
        soil_unit_weight_kn_m3=19.0,
        friction_angle_deg=30.0,
        wall_weight_kn_per_m=600.0,
        base_width_m=4.0,
        base_friction_coefficient=0.5,
    )
    assert sound["state"] == "acceptable"
    light = retaining.wall_stability_assessment(
        wall_height_m=6.0,
        soil_unit_weight_kn_m3=19.0,
        friction_angle_deg=30.0,
        wall_weight_kn_per_m=200.0,
        base_width_m=2.0,
        base_friction_coefficient=0.5,
    )
    assert light["state"] == "sliding_risk"
