"""Tests for elastomeric bearing pads."""

import pytest

from spanmark.bearing_pad import pad_assessment, pad_rotation_capacity
from spanmark.errors import ValidationError


def test_pad_assessment() -> None:
    result = pad_assessment(
        pad_length_mm=400.0,
        pad_width_mm=300.0,
        rubber_thickness_mm=60.0,
        vertical_load_kn=600.0,
        horizontal_movement_mm=30.0,
    )
    assert result["compressive_stress_mpa"] == 5.0
    assert result["shear_strain"] == 0.5
    assert result["state"] == "pad_adequate"


def test_pad_rotation_capacity() -> None:
    result = pad_rotation_capacity(
        pad_length_mm=400.0,
        rubber_thickness_mm=60.0,
        compressive_stress_mpa=5.0,
        shape_factor=1.43,
    )
    assert result["rotation_capacity_rad"] == 0.3885
    assert result["state"] == "pad_rotation_capacity_ample"


def _pad(load: float, movement: float) -> dict:
    return pad_assessment(
        pad_length_mm=400.0,
        pad_width_mm=300.0,
        rubber_thickness_mm=60.0,
        vertical_load_kn=load,
        horizontal_movement_mm=movement,
    )


def test_pad_assessment_bands() -> None:
    excessive = _pad(600.0, 50.0)
    assert excessive["shear_strain"] == 0.8333
    assert excessive["state"] == "pad_shear_strain_excessive"
    stressed = _pad(1500.0, 30.0)
    assert stressed["compressive_stress_mpa"] == 12.5
    assert stressed["state"] == "pad_compressive_stress_high"
    with pytest.raises(ValidationError, match="horizontal movement"):
        _pad(600.0, -1.0)


def test_pad_rotation_bands() -> None:
    low = pad_rotation_capacity(
        pad_length_mm=400.0, rubber_thickness_mm=20.0, compressive_stress_mpa=1.0, shape_factor=5.0
    )
    assert low["rotation_capacity_rad"] == 0.007407
    assert low["state"] == "pad_rotation_capacity_modest"
    very_low = pad_rotation_capacity(
        pad_length_mm=400.0, rubber_thickness_mm=20.0, compressive_stress_mpa=0.5, shape_factor=5.0
    )
    assert very_low["rotation_capacity_rad"] == 0.003704
    assert very_low["state"] == "pad_rotation_capacity_low"
