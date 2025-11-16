"""Shrinkage screening values."""

from __future__ import annotations

import pytest

from spanmark import shrinkage
from spanmark.errors import ValidationError


def test_strain() -> None:
    strain = shrinkage.shrinkage_strain_microstrain
    assert strain(humidity_pct=60.0, thickness_mm=200.0, water_cement_ratio=0.5) == 450.0


def test_assessment_states() -> None:
    severe = shrinkage.shrinkage_assessment(
        humidity_pct=40.0,
        thickness_mm=150.0,
        water_cement_ratio=0.6,
        joint_spacing_m=30.0,
        seal_width_mm=20.0,
    )
    assert severe["state"] == "seal_overstretched"
    assert severe["joint_movement_mm"] == 21.384
    sound = shrinkage.shrinkage_assessment(
        humidity_pct=80.0,
        thickness_mm=300.0,
        water_cement_ratio=0.4,
        joint_spacing_m=20.0,
        seal_width_mm=30.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["shrinkage_microstrain"] == 252.0


def test_validation() -> None:
    with pytest.raises(ValidationError):
        shrinkage.shrinkage_strain_microstrain(
            humidity_pct=5.0, thickness_mm=200.0, water_cement_ratio=0.5
        )


def test_restrained_shrinkage_cracks_slab() -> None:
    result = shrinkage.restrained_shrinkage_stress(
        shrinkage_microstrain=500.0,
        modulus_gpa=30.0,
        creep_coefficient=2.0,
        restraint_share=0.8,
        tensile_strength_mpa=3.0,
    )
    assert result["elastic_stress_mpa"] == 12.0
    assert result["relaxed_stress_mpa"] == 4.0
    assert result["stress_to_tensile_ratio"] == 1.3333
    assert result["state"] == "restrained_shrinkage_cracks_slab"


def test_restrained_shrinkage_workable_on_sliding_bearings() -> None:
    result = shrinkage.restrained_shrinkage_stress(
        shrinkage_microstrain=500.0,
        modulus_gpa=30.0,
        creep_coefficient=2.0,
        restraint_share=0.2,
        tensile_strength_mpa=3.0,
    )
    assert result["relaxed_stress_mpa"] == 1.0
    assert result["state"] == "restrained_shrinkage_workable"


def test_restrained_shrinkage_validation() -> None:
    with pytest.raises(ValidationError):
        shrinkage.restrained_shrinkage_stress(
            shrinkage_microstrain=500.0,
            modulus_gpa=30.0,
            creep_coefficient=2.0,
            restraint_share=1.5,
            tensile_strength_mpa=3.0,
        )
