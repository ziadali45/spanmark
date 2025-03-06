"""Modular expansion joint gap and gland screening."""

from __future__ import annotations

import pytest

from spanmark import modular_joint
from spanmark.errors import ValidationError

_BASE = {
    "total_movement_mm": 240.0,
    "gap_count": 4,
    "unevenness_factor": 1.2,
    "installed_gap_mm": 30.0,
    "gland_free_width_mm": 120.0,
    "centre_beam_span_m": 3.0,
    "wheel_load_kn": 100.0,
    "beam_capacity_kn": 100.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return modular_joint.modular_joint_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_movement_per_gap_and_gland_strain() -> None:
    per_gap = modular_joint.movement_per_gap_mm(
        total_movement_mm=240.0, gap_count=4, unevenness_factor=1.2
    )
    assert per_gap == 72.0
    assert modular_joint.gland_strain(gap_opening_mm=66.0, gland_free_width_mm=120.0) == 0.55


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["maximum_gap_opening_mm"] == 66.0
    assert answer["state"] == "acceptable"
    assert _assess(total_movement_mm=400.0)["state"] == "gap_opening_excessive"
    assert _assess(gland_free_width_mm=80.0)["state"] == "gland_strain_high"
    assert _assess(beam_capacity_kn=50.0)["state"] == "centre_beam_overloaded"


def test_modular_joint_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(gap_count=0)


_PLOUGH = {
    "beam_height_above_deck_mm": 3.0,
    "plough_speed_kmh": 30.0,
    "impact_capacity_kn": 200.0,
    "blade_mass_kg": 400.0,
    "spring_rate_kn_mm": 1.0,
    "deflection_mm": 100.0,
}


def _plough(**overrides: float) -> dict[str, object]:
    return modular_joint.plough_assessment(**{**_PLOUGH, **overrides})  # type: ignore[arg-type]


def test_plough_states() -> None:
    answer = _plough()
    assert answer["trip_force_kn"] == 100.0
    assert answer["state"] == "acceptable"
    assert _plough(beam_height_above_deck_mm=25.0)["state"] == "beam_proud_of_deck"
    assert _plough(spring_rate_kn_mm=3.0)["state"] == "trip_force_exceeds_capacity"
    fast = _plough(plough_speed_kmh=80.0, blade_mass_kg=2_000.0)
    assert fast["state"] == "impact_energy_excessive"
    with pytest.raises(ValidationError):
        _plough(beam_height_above_deck_mm=200.0)
