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


_BLOCK = {
    "tension_area_mm2": 2_000.0,
    "shear_area_mm2": 6_000.0,
    "ultimate_strength_mpa": 490.0,
    "yield_strength_mpa": 355.0,
    "applied_force_kn": 1_500.0,
    "edge_distance_mm": 50.0,
    "bolt_diameter_mm": 24.0,
}


def _block(**overrides: float) -> dict[str, object]:
    return gusset.block_shear_assessment(**{**_BLOCK, **overrides})  # type: ignore[arg-type]


def test_block_shear_states() -> None:
    answer = _block()
    assert answer["block_shear_capacity_kn"] == 2_258.0
    assert answer["state"] == "acceptable"
    assert _block(applied_force_kn=2_500.0)["state"] == "block_shear_capacity_exceeded"
    assert _block(edge_distance_mm=30.0)["state"] == "edge_distance_insufficient"
    assert _block(applied_force_kn=2_000.0)["state"] == "block_shear_share_high"
    with pytest.raises(ValidationError):
        _block(bolt_diameter_mm=0.0)
