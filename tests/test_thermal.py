"""Thermal actions: expansion travel, gradients, restraint."""

from __future__ import annotations

import pytest

from spanmark import thermal
from spanmark.errors import ValidationError


def test_expansion_and_movement_range() -> None:
    # Steel at 12 microstrain per degree: 100 m through 30 degrees
    # grows 36 mm.
    assert thermal.expansion_mm("steel", 100.0, 30.0) == pytest.approx(36.0)
    assert thermal.movement_range_mm("concrete", 60.0, -10.0, 35.0) == pytest.approx(27.0)
    assert thermal.installation_offset_mm("steel", 100.0, 30.0, 10.0) == pytest.approx(24.0)
    with pytest.raises(ValidationError, match="material must be one of"):
        thermal.expansion_mm("glass", 100.0, 30.0)
    with pytest.raises(ValidationError, match="below min_temperature"):
        thermal.movement_range_mm("steel", 100.0, 30.0, 10.0)


def test_gradient_stress_and_restraint_force() -> None:
    stress = thermal.gradient_stress_mpa(
        elastic_modulus_gpa=35.0, material="concrete", gradient_c=20.0, restraint_factor=0.5
    )
    assert stress == pytest.approx(1.75)
    force = thermal.restraint_force_kn(
        elastic_modulus_gpa=200.0,
        cross_section_m2=0.5,
        material="steel",
        temperature_change_c=30.0,
        restraint_factor=1.0,
    )
    # Fully restrained steel: 200 GPa times 360 microstrain over
    # half a square metre is 36,000 kN of thrust.
    assert force == pytest.approx(36_000.0)


def _assess(*, joint_capacity_mm: float = 80.0, gradient_c: float = 10.0) -> dict[str, object]:
    return thermal.thermal_assessment(
        material="steel",
        length_m=100.0,
        min_temperature_c=-10.0,
        max_temperature_c=40.0,
        installed_at_c=15.0,
        joint_capacity_mm=joint_capacity_mm,
        gradient_c=gradient_c,
        elastic_modulus_gpa=200.0,
    )


def test_thermal_assessment_states() -> None:
    # 100 m of steel through 50 degrees travels 60 mm.
    assessed = _assess()
    assert assessed["movement_range_mm"] == pytest.approx(60.0)
    assert assessed["state"] == "acceptable"
    assert _assess(joint_capacity_mm=50.0)["state"] == "joint_capacity_exceeded"
    assert _assess(joint_capacity_mm=65.0)["state"] == "joint_travel_high"
    assert _assess(gradient_c=22.0)["state"] == "gradient_alert"
