"""Incremental launching force and nose moment screening."""

from __future__ import annotations

import pytest

from spanmark import launching
from spanmark.errors import ValidationError

_BASE = {
    "deck_weight_kn": 60_000.0,
    "friction_coefficient": 0.03,
    "grade_pct": 1.0,
    "jack_capacity_kn": 4_000.0,
    "nose_weight_kn_per_m": 8.0,
    "cantilever_m": 35.0,
    "nose_moment_capacity_knm": 8_000.0,
    "pier_reaction_kn": 12_000.0,
    "bearing_area_m2": 1.2,
}


def _assess(**overrides: float) -> dict[str, object]:
    return launching.launching_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_launch_force_and_nose_moment() -> None:
    push = launching.launch_force_kn(
        deck_weight_kn=60_000.0, friction_coefficient=0.03, grade_pct=1.0
    )
    assert push == 2_400.0
    assert launching.nose_moment_knm(nose_weight_kn_per_m=8.0, cantilever_m=35.0) == 4_900.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["bearing_pressure_mpa"] == 10.0
    assert answer["state"] == "acceptable"
    assert _assess(jack_capacity_kn=2_000.0)["state"] == "jack_capacity_exceeded"
    assert _assess(cantilever_m=50.0)["state"] == "nose_moment_exceeded"
    assert _assess(friction_coefficient=0.08, jack_capacity_kn=9_000.0)["state"] == (
        "sliding_friction_high"
    )
    assert _assess(bearing_area_m2=0.4)["state"] == "temporary_bearing_pressure_high"


def test_launching_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(friction_coefficient=0.9)


_GUIDE = {
    "wind_load_kn": 400.0,
    "guide_capacity_kn": 800.0,
    "lateral_offset_mm": 30.0,
    "offset_tolerance_mm": 50.0,
    "skew_angle_deg": 1.0,
    "deck_length_m": 200.0,
}


def _guide(**overrides: float) -> dict[str, object]:
    return launching.lateral_guide_assessment(**{**_GUIDE, **overrides})  # type: ignore[arg-type]


def test_lateral_guide_states() -> None:
    answer = _guide()
    assert answer["skew_drift_mm"] == 34.9101
    assert answer["state"] == "acceptable"
    assert _guide(wind_load_kn=1_000.0)["state"] == "guide_capacity_exceeded"
    assert _guide(lateral_offset_mm=80.0)["state"] == "lateral_offset_excessive"
    assert _guide(skew_angle_deg=5.0)["state"] == "skew_drift_excessive"
    with pytest.raises(ValidationError):
        _guide(skew_angle_deg=120.0)
