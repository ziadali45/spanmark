"""Falsework leg load, buckling, and foundation screening."""

from __future__ import annotations

import pytest

from spanmark import falsework
from spanmark.errors import ValidationError


def _assess(**overrides: float) -> dict[str, object]:
    inputs: dict[str, object] = {
        "total_load_kn": 4_000.0,
        "leg_count": 20,
        "eccentricity_factor": 1.25,
        "leg_capacity_kn": 400.0,
        "modulus_gpa": 200.0,
        "inertia_mm4": 2_000_000.0,
        "effective_length_mm": 3_000.0,
        "radius_of_gyration_mm": 40.0,
        "sole_plate_area_m2": 2.0,
    }
    inputs.update(overrides)
    return falsework.falsework_assessment(**inputs)  # type: ignore[arg-type]


def test_worst_leg_and_buckling_capacity() -> None:
    load = falsework.leg_load_kn(total_load_kn=4_000.0, leg_count=20, eccentricity_factor=1.25)
    assert load == 250.0
    buckling = falsework.euler_capacity_kn(
        modulus_gpa=200.0, inertia_mm4=2_000_000.0, effective_length_mm=3_000.0
    )
    assert buckling == 438.649


def test_acceptable_tower_reports_each_measure() -> None:
    answer = _assess()
    assert answer["governing_capacity_kn"] == 400.0
    assert answer["slenderness"] == 75.0
    assert answer["foundation_pressure_kpa"] == 125.0
    assert answer["state"] == "acceptable"


def test_overload_slenderness_and_pressure_are_named() -> None:
    assert _assess(total_load_kn=8_000.0)["state"] == "leg_overloaded"
    assert _assess(radius_of_gyration_mm=15.0)["state"] == "leg_too_slender"
    assert _assess(sole_plate_area_m2=1.0)["state"] == "foundation_pressure_high"


def test_falsework_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        falsework.leg_load_kn(total_load_kn=4_000.0, leg_count=0, eccentricity_factor=1.25)
    with pytest.raises(ValidationError):
        _assess(eccentricity_factor=0.5)
