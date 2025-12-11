"""Liquefaction triggering screening."""

from __future__ import annotations

import pytest

from spanmark import liquefaction
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "peak_acceleration_g": 0.3,
    "total_stress_kpa": 120.0,
    "effective_stress_kpa": 70.0,
    "cyclic_resistance_ratio": 0.45,
    "fines_share": 0.1,
    "saturation_share": 1.0,
    "layer_depth_m": 6.0,
}


_assess = assess_with(_BASE, liquefaction.liquefaction_assessment)


def test_cyclic_stress_ratio() -> None:
    ratio = liquefaction.cyclic_stress_ratio(
        peak_acceleration_g=0.3, total_stress_kpa=120.0, effective_stress_kpa=70.0
    )
    assert ratio == 0.3343


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["factor_of_safety"] == 1.3461
    assert answer["state"] == "acceptable"
    assert _assess(saturation_share=0.5)["state"] == "not_saturated"
    assert _assess(cyclic_resistance_ratio=0.25)["state"] == "liquefaction_triggered"
    assert _assess(cyclic_resistance_ratio=0.38)["state"] == "factor_of_safety_low"
    assert _assess(fines_share=0.5)["state"] == "fines_content_high"


def test_liquefaction_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(fines_share=1.5)


def test_lateral_spreading_minor() -> None:
    result = liquefaction.lateral_spreading_displacement(
        liquefied_thickness_m=3.0,
        ground_slope_pct=1.0,
        distance_to_free_face_m=10.0,
        peak_acceleration_g=0.25,
        pile_diameter_m=1.0,
    )
    assert result["predicted_displacement_m"] == 0.36
    assert result["spreading_band"] == "major_spreading_pile_bending"
    assert result["state"] == "spreading_minor_cracking_expected"


def test_lateral_spreading_shears_piles() -> None:
    result = liquefaction.lateral_spreading_displacement(
        liquefied_thickness_m=8.0,
        ground_slope_pct=4.0,
        distance_to_free_face_m=10.0,
        peak_acceleration_g=0.4,
        pile_diameter_m=0.6,
    )
    assert result["predicted_displacement_m"] == 3.072
    assert result["spreading_band"] == "catastrophic_spreading"
    assert result["state"] == "spreading_shears_piles"
