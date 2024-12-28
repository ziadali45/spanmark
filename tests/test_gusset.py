"""Gusset plate Whitmore and strip buckling screening."""

from __future__ import annotations

import pytest

from spanmark import gusset
from spanmark.errors import ValidationError

_BASE = {
    "diagonal_force_kn": 4_000.0,
    "connection_length_mm": 600.0,
    "last_row_width_mm": 300.0,
    "thickness_mm": 25.0,
    "original_thickness_mm": 25.0,
    "modulus_gpa": 200.0,
    "unbraced_length_mm": 500.0,
    "yield_strength_mpa": 355.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return gusset.gusset_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_whitmore_width_and_buckling_stress() -> None:
    width = gusset.whitmore_width_mm(connection_length_mm=600.0, last_row_width_mm=300.0)
    assert width == 992.82
    buckling = gusset.strip_buckling_mpa(
        modulus_gpa=200.0, thickness_mm=25.0, unbraced_length_mm=500.0
    )
    assert buckling == 411.234


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["plate_stress_mpa"] == 161.157
    assert answer["state"] == "acceptable"
    assert _assess(diagonal_force_kn=9_000.0)["state"] == "whitmore_yielding"
    assert _assess(unbraced_length_mm=1_200.0)["state"] == "strip_buckling"
    loss = _assess(thickness_mm=18.0, diagonal_force_kn=2_000.0)
    assert loss["state"] == "section_loss_high"


def test_gusset_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(thickness_mm=0.0)
