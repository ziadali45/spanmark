"""Seismic pounding gap screening."""

from __future__ import annotations

import pytest

from spanmark import pounding
from spanmark.errors import ValidationError

_BASE = {
    "displacement_a_mm": 120.0,
    "displacement_b_mm": 90.0,
    "correlation": 0.0,
    "provided_gap_mm": 200.0,
    "thermal_closure_mm": 30.0,
    "seat_width_mm": 300.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return pounding.pounding_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_required_gap_combination() -> None:
    uncorrelated = pounding.required_gap_mm(
        displacement_a_mm=120.0, displacement_b_mm=90.0, correlation=0.0
    )
    assert uncorrelated == 150.0
    correlated = pounding.required_gap_mm(
        displacement_a_mm=120.0, displacement_b_mm=90.0, correlation=1.0
    )
    assert correlated == 30.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["available_gap_mm"] == 170.0
    assert answer["state"] == "acceptable"
    assert _assess(provided_gap_mm=150.0)["state"] == "gap_insufficient_for_pounding"
    assert _assess(seat_width_mm=100.0)["state"] == "seat_width_insufficient"
    assert _assess(provided_gap_mm=400.0)["state"] == "gap_excessive"


def test_pounding_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(correlation=1.5)
