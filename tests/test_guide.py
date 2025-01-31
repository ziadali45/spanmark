"""Lateral guide bearing screening."""

from __future__ import annotations

import pytest

from spanmark import guide
from spanmark.errors import ValidationError

_BASE = {
    "wind_load_kn": 900.0,
    "centrifugal_kn": 300.0,
    "guide_count": 4,
    "guide_capacity_kn": 500.0,
    "gap_mm": 10.0,
    "thermal_force_kn": 200.0,
    "anchor_capacity_kn": 400.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return guide.guide_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_guide_force() -> None:
    force = guide.guide_force_kn(wind_load_kn=900.0, centrifugal_kn=300.0, guide_count=4)
    assert force == 300.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["guide_force_kn"] == 300.0
    assert answer["state"] == "acceptable"
    assert _assess(guide_capacity_kn=250.0)["state"] == "guide_capacity_exceeded"
    assert _assess(thermal_force_kn=500.0)["state"] == "anchor_capacity_exceeded"
    assert _assess(gap_mm=40.0)["state"] == "guide_gap_excessive"


def test_guide_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(guide_count=0)
