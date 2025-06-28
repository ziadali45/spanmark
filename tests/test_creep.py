"""Creep screening values."""

from __future__ import annotations

import pytest

from spanmark import creep
from spanmark.errors import ValidationError


def test_coefficient_and_strain() -> None:
    coefficient = creep.creep_coefficient
    assert coefficient(age_at_loading_days=28.0, humidity_pct=70.0, thickness_mm=300.0) == 1.4287
    strain = creep.creep_strain_microstrain
    assert strain(stress_mpa=10.0, modulus_gpa=35.0, coefficient=2.0) == 571.43


def test_assessment_states() -> None:
    severe = creep.creep_assessment(
        age_at_loading_days=7.0,
        humidity_pct=40.0,
        thickness_mm=150.0,
        stress_mpa=12.0,
        modulus_gpa=32.0,
        steel_modulus_gpa=195.0,
        prestress_mpa=1200.0,
    )
    assert severe["state"] == "prestress_loss_high"
    assert severe["prestress_loss_share"] == 0.1559
    mild = creep.creep_assessment(
        age_at_loading_days=90.0,
        humidity_pct=80.0,
        thickness_mm=600.0,
        stress_mpa=8.0,
        modulus_gpa=38.0,
        steel_modulus_gpa=195.0,
        prestress_mpa=1200.0,
    )
    assert mild["state"] == "acceptable"
    assert mild["creep_coefficient"] == 0.9645


def test_validation() -> None:
    with pytest.raises(ValidationError):
        creep.creep_coefficient(age_at_loading_days=0.0, humidity_pct=70.0, thickness_mm=300.0)
