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


_BOLTS = {
    "uplift_kn": 600.0,
    "bolt_count": 4,
    "bolt_capacity_kn": 250.0,
    "embedment_mm": 400.0,
    "bolt_diameter_mm": 36.0,
    "prying_factor": 1.25,
}


def _bolts(**overrides: float) -> dict[str, object]:
    return plinth.anchor_bolt_assessment(**{**_BOLTS, **overrides})  # type: ignore[arg-type]


def test_anchor_bolt_states() -> None:
    answer = _bolts()
    assert answer["bolt_load_kn"] == 187.5
    assert answer["state"] == "acceptable"
    assert _bolts(bolt_capacity_kn=150.0)["state"] == "bolt_capacity_exceeded"
    assert _bolts(embedment_mm=200.0)["state"] == "embedment_insufficient"
    assert _bolts(bolt_capacity_kn=220.0)["state"] == "bolt_load_share_high"
    with pytest.raises(ValidationError):
        _bolts(bolt_count=0)
