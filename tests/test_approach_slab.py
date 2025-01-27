"""Approach slab rotation and bump screening."""

from __future__ import annotations

import pytest

from spanmark import approach_slab
from spanmark.errors import ValidationError

_BASE = {
    "settlement_mm": 40.0,
    "slab_length_m": 8.0,
    "void_depth_mm": 50.0,
    "slab_thickness_mm": 300.0,
    "axle_load_kn": 115.0,
    "impact_factor": 1.3,
    "joint_capacity_kn": 200.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return approach_slab.approach_slab_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_rotation() -> None:
    assert approach_slab.rotation(settlement_mm=40.0, slab_length_m=8.0) == 0.005


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["joint_load_kn"] == 149.5
    assert answer["state"] == "acceptable"
    assert _assess(void_depth_mm=400.0)["state"] == "void_exceeds_slab_thickness"
    assert _assess(impact_factor=2.0)["state"] == "joint_impact_exceeded"
    assert _assess(settlement_mm=120.0)["state"] == "rotation_bump"


def test_approach_slab_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(impact_factor=0.5)
