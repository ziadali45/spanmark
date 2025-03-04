"""Bonded FRP debonding and anchorage screening."""

from __future__ import annotations

import pytest

from spanmark import frp
from spanmark.errors import ValidationError

_BASE = {
    "concrete_strength_mpa": 36.0,
    "fibre_modulus_gpa": 165.0,
    "fibre_thickness_mm": 1.2,
    "fibre_width_mm": 300.0,
    "design_strain": 0.004,
    "anchorage_length_mm": 300.0,
    "pull_off_strength_mpa": 2.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return frp.frp_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_debonding_strain_and_bond_length() -> None:
    strain = frp.debonding_strain(
        concrete_strength_mpa=36.0, fibre_modulus_gpa=165.0, fibre_thickness_mm=1.2
    )
    assert strain == 0.005528
    length = frp.effective_bond_length_mm(
        fibre_modulus_gpa=165.0, fibre_thickness_mm=1.2, concrete_strength_mpa=36.0
    )
    assert length == 181.66


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["fibre_force_kn"] == 237.6
    assert answer["state"] == "acceptable"
    assert _assess(design_strain=0.008)["state"] == "debonding_strain_exceeded"
    assert _assess(anchorage_length_mm=100.0)["state"] == "anchorage_length_low"
    assert _assess(pull_off_strength_mpa=1.0)["state"] == "substrate_pull_off_low"


def test_frp_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(design_strain=0.5)


_FIRE = {
    "glass_transition_c": 80.0,
    "service_temperature_c": 45.0,
    "protection_thickness_mm": 25.0,
    "fire_duration_minutes": 60.0,
    "protection_rating_minutes": 90.0,
    "uv_exposure_share": 0.8,
}


def _fire(**overrides: float) -> dict[str, object]:
    return frp.fire_assessment(**{**_FIRE, **overrides})  # type: ignore[arg-type]


def test_fire_states() -> None:
    answer = _fire()
    assert answer["temperature_margin_c"] == 35.0
    assert answer["state"] == "acceptable"
    assert _fire(service_temperature_c=70.0)["state"] == "glass_transition_margin_low"
    assert _fire(protection_rating_minutes=30.0)["state"] == "fire_protection_insufficient"
    assert _fire(protection_thickness_mm=2.0)["state"] == "uv_protection_insufficient"
    with pytest.raises(ValidationError):
        _fire(uv_exposure_share=1.5)
