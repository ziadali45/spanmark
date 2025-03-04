"""Elastomeric pad shear, compression, and slip screening."""

from __future__ import annotations

import pytest

from spanmark import elastomeric
from spanmark.errors import ValidationError


def _assess(**overrides: float) -> dict[str, object]:
    inputs = {
        "length_mm": 400.0,
        "width_mm": 300.0,
        "layer_mm": 12.0,
        "rubber_mm": 60.0,
        "vertical_load_kn": 900.0,
        "displacement_mm": 20.0,
        "shear_modulus_mpa": 1.0,
        "friction_coefficient": 0.2,
    }
    inputs.update(overrides)
    return elastomeric.elastomeric_assessment(**inputs)  # type: ignore[arg-type]


def test_shape_factor_and_shear_force() -> None:
    assert elastomeric.shape_factor(length_mm=400.0, width_mm=300.0, layer_mm=12.0) == 7.143
    force = elastomeric.shear_force_kn(
        shear_modulus_mpa=1.0, plan_area_mm2=120_000.0, displacement_mm=20.0, rubber_mm=60.0
    )
    assert force == 40.0


def test_acceptable_pad_reports_each_measure() -> None:
    answer = _assess()
    assert answer["shear_strain"] == 0.3333
    assert answer["compressive_stress_mpa"] == 7.5
    assert answer["friction_capacity_kn"] == 180.0
    assert answer["state"] == "acceptable"


def test_excessive_strain_and_slip_are_named() -> None:
    assert _assess(displacement_mm=40.0)["state"] == "shear_strain_excessive"
    assert _assess(vertical_load_kn=300.0, friction_coefficient=0.05)["state"] == "slip_risk"
    assert _assess(vertical_load_kn=1_500.0)["state"] == "compressive_stress_high"


def test_pad_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        elastomeric.shape_factor(length_mm=0.0, width_mm=300.0, layer_mm=12.0)
    with pytest.raises(ValidationError):
        _assess(friction_coefficient=1.5)
