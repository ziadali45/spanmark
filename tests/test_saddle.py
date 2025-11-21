"""Cable saddle friction and slip screening."""

from __future__ import annotations

import pytest

from spanmark import saddle
from spanmark.errors import ValidationError

_BASE = {
    "cable_tension_kn": 50_000.0,
    "friction_coefficient": 0.15,
    "wrap_angle_deg": 40.0,
    "unbalanced_load_kn": 2_000.0,
    "contact_pressure_mpa": 80.0,
    "pressure_limit_mpa": 120.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return saddle.saddle_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_friction_capacity() -> None:
    capacity = saddle.friction_capacity_kn(
        cable_tension_kn=50_000.0, friction_coefficient=0.15, wrap_angle_deg=40.0
    )
    assert capacity == 5_519.9692


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["slip_factor"] == 2.76
    assert answer["state"] == "acceptable"
    assert _assess(contact_pressure_mpa=150.0)["state"] == "contact_pressure_exceeded"
    assert _assess(unbalanced_load_kn=8_000.0)["state"] == "cable_slip_expected"
    assert _assess(unbalanced_load_kn=4_000.0)["state"] == "slip_factor_low"


def test_saddle_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(wrap_angle_deg=270.0)


_DEVIATOR = {
    "tendon_force_kn": 4_000.0,
    "deviation_angle_deg": 12.0,
    "deviator_capacity_kn": 1_200.0,
    "saddle_radius_m": 3.0,
    "tendon_diameter_mm": 100.0,
}


def _deviator(**overrides: float) -> dict[str, object]:
    return saddle.deviator_assessment(**{**_DEVIATOR, **overrides})  # type: ignore[arg-type]


def test_deviator_states() -> None:
    answer = _deviator()
    assert answer["radial_force_kn"] == 836.2277
    assert answer["state"] == "acceptable"
    assert _deviator(deviator_capacity_kn=700.0)["state"] == "deviator_capacity_exceeded"
    assert _deviator(saddle_radius_m=1.5)["state"] == "bend_radius_too_tight"
    assert _deviator(deviator_capacity_kn=900.0)["state"] == "deviator_share_high"
    with pytest.raises(ValidationError):
        _deviator(deviation_angle_deg=120.0)


def test_strand_bending_workable() -> None:
    result = saddle.strand_bending_at_saddle(
        wire_diameter_mm=5.0,
        saddle_radius_mm=2_500.0,
        tensile_stress_mpa=600.0,
        wire_strength_mpa=1_770.0,
        elastic_modulus_gpa=200.0,
    )
    assert result["bending_stress_mpa"] == 200.0
    assert result["combined_stress_mpa"] == 800.0
    assert result["state"] == "strand_bending_workable"


def test_strand_bending_tight_saddle() -> None:
    result = saddle.strand_bending_at_saddle(
        wire_diameter_mm=5.0,
        saddle_radius_mm=800.0,
        tensile_stress_mpa=600.0,
        wire_strength_mpa=1_770.0,
        elastic_modulus_gpa=200.0,
    )
    assert result["bending_stress_mpa"] == 625.0
    assert result["state"] == "saddle_radius_taxes_wires"
