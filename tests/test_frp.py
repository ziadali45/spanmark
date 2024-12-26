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
