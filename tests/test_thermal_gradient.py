"""Thermal gradient screening values."""

from __future__ import annotations

import pytest

from spanmark import thermal_gradient
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    severe = thermal_gradient.thermal_gradient_assessment(
        top_temperature_c=45.0,
        bottom_temperature_c=20.0,
        depth_m=1.5,
        span_m=60.0,
        modulus_gpa=35.0,
    )
    assert severe["state"] == "gradient_severe"
    assert severe["camber_mm"] == 90.0
    mild = thermal_gradient.thermal_gradient_assessment(
        top_temperature_c=28.0,
        bottom_temperature_c=22.0,
        depth_m=2.0,
        span_m=40.0,
        modulus_gpa=35.0,
    )
    assert mild["state"] == "acceptable"
    assert mild["fibre_stress_mpa"] == 1.26


def test_validation() -> None:
    with pytest.raises(ValidationError):
        thermal_gradient.thermal_gradient_assessment(
            top_temperature_c=45.0,
            bottom_temperature_c=20.0,
            depth_m=0.0,
            span_m=60.0,
            modulus_gpa=35.0,
        )
