"""Bonded overlay interface shear screening."""

from __future__ import annotations

import pytest

from spanmark import overlay
from spanmark.errors import ValidationError

_BASE = {
    "shrinkage_microstrain": 200.0,
    "modulus_gpa": 20.0,
    "restraint_factor": 0.1,
    "expansion_difference_per_c": 0.0000005,
    "temperature_swing_c": 30.0,
    "pull_off_strength_mpa": 2.0,
    "thickness_mm": 50.0,
    "delaminated_share": 0.02,
}


def _assess(**overrides: float) -> dict[str, object]:
    return overlay.overlay_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_shrinkage_and_thermal_shear() -> None:
    shrinkage = overlay.shrinkage_shear_mpa(
        shrinkage_microstrain=200.0, modulus_gpa=20.0, restraint_factor=0.1
    )
    assert shrinkage == 0.4
    thermal = overlay.thermal_shear_mpa(
        expansion_difference_per_c=0.0000005, temperature_swing_c=30.0, modulus_gpa=20.0
    )
    assert thermal == 0.3


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["shear_share"] == 0.35
    assert answer["state"] == "acceptable"
    assert _assess(delaminated_share=0.2)["state"] == "delamination_widespread"
    assert _assess(pull_off_strength_mpa=1.0)["state"] == "interface_shear_high"
    assert _assess(thickness_mm=20.0)["state"] == "overlay_too_thin"


def test_overlay_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(restraint_factor=2.0)
