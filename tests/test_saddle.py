"""Cable saddle friction and slip screening."""

from __future__ import annotations

import pytest

from spanmark import saddle
from spanmark.errors import ValidationError

_BASE = {
    "cable_tension_kn": 50_000.0,
    "friction_coefficient": 0.15,
    "wrap_angle_deg": 40.0,
    "unbalanced_load_kn": 2_000.0,
    "contact_pressure_mpa": 80.0,
    "pressure_limit_mpa": 120.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return saddle.saddle_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_friction_capacity() -> None:
    capacity = saddle.friction_capacity_kn(
        cable_tension_kn=50_000.0, friction_coefficient=0.15, wrap_angle_deg=40.0
    )
    assert capacity == 5_519.9692


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["slip_factor"] == 2.76
    assert answer["state"] == "acceptable"
    assert _assess(contact_pressure_mpa=150.0)["state"] == "contact_pressure_exceeded"
    assert _assess(unbalanced_load_kn=8_000.0)["state"] == "cable_slip_expected"
    assert _assess(unbalanced_load_kn=4_000.0)["state"] == "slip_factor_low"


def test_saddle_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(wrap_angle_deg=270.0)
