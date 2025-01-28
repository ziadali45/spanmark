"""Bearing plinth pressure and level screening."""

from __future__ import annotations

import pytest

from spanmark import plinth
from spanmark.errors import ValidationError

_BASE = {
    "load_kn": 4_000.0,
    "length_mm": 800.0,
    "width_mm": 600.0,
    "grout_strength_mpa": 40.0,
    "plinth_height_mm": 200.0,
    "edge_distance_mm": 300.0,
    "level_error_mm": 1.0,
    "level_tolerance_mm": 3.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return plinth.plinth_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_bearing_pressure() -> None:
    pressure = plinth.bearing_pressure_mpa(load_kn=4_000.0, length_mm=800.0, width_mm=600.0)
    assert pressure == 8.3333


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["bearing_pressure_mpa"] == 8.3333
    assert answer["state"] == "acceptable"
    assert _assess(grout_strength_mpa=5.0)["state"] == "grout_pressure_exceeded"
    assert _assess(edge_distance_mm=100.0)["state"] == "edge_distance_insufficient"
    assert _assess(level_error_mm=6.0)["state"] == "level_out_of_tolerance"


def test_plinth_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(level_error_mm=-1.0)
