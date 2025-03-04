"""Gabion wall sliding and overturning screening."""

from __future__ import annotations

import pytest

from spanmark import gabion
from spanmark.errors import ValidationError

_BASE = {
    "height_m": 4.0,
    "base_width_m": 3.0,
    "stone_density_kn_m3": 26.0,
    "void_share": 0.35,
    "earth_thrust_kn_per_m": 60.0,
    "thrust_height_m": 1.33,
    "base_friction": 0.6,
    "bearing_capacity_kpa": 150.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return gabion.gabion_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_wall_weight() -> None:
    weight = gabion.wall_weight_kn_per_m(
        height_m=4.0, base_width_m=3.0, stone_density_kn_m3=26.0, void_share=0.35
    )
    assert weight == 202.8


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["sliding_factor"] == 2.028
    assert answer["state"] == "acceptable"
    assert _assess(earth_thrust_kn_per_m=120.0)["state"] == "sliding_factor_low"
    assert _assess(thrust_height_m=3.0)["state"] == "overturning_factor_low"
    assert _assess(bearing_capacity_kpa=50.0)["state"] == "bearing_pressure_exceeded"


def test_gabion_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(void_share=1.5)
