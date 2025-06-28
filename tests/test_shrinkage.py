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
