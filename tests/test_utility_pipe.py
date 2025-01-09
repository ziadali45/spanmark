"""Attached utility pipe thrust and expansion screening."""

from __future__ import annotations

import pytest

from spanmark import utility_pipe
from spanmark.errors import ValidationError

_BASE = {
    "pressure_kpa": 1_000.0,
    "diameter_mm": 600.0,
    "bend_angle_deg": 90.0,
    "thrust_capacity_kn": 600.0,
    "pipe_weight_kn_per_m": 3.0,
    "hanger_spacing_m": 6.0,
    "hanger_capacity_kn": 30.0,
    "length_m": 200.0,
    "temperature_swing_c": 40.0,
    "expansion_per_c": 0.000012,
    "loop_capacity_mm": 150.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return utility_pipe.utility_pipe_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_pressure_thrust_and_expansion() -> None:
    thrust = utility_pipe.pressure_thrust_kn(
        pressure_kpa=1_000.0, diameter_mm=600.0, bend_angle_deg=90.0
    )
    assert thrust == 399.8595
    expansion = utility_pipe.thermal_expansion_mm(
        length_m=200.0, temperature_swing_c=40.0, expansion_per_c=0.000012
    )
    assert expansion == 96.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["hanger_load_kn"] == 18.0
    assert answer["state"] == "acceptable"
    assert _assess(thrust_capacity_kn=300.0)["state"] == "thrust_capacity_exceeded"
    assert _assess(loop_capacity_mm=50.0)["state"] == "expansion_loop_insufficient"
    assert _assess(hanger_spacing_m=10.0)["state"] == "hanger_load_high"


def test_utility_pipe_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(bend_angle_deg=270.0)
