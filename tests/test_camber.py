"""Girder camber growth under creep screening."""

from __future__ import annotations

import pytest

from spanmark import camber
from spanmark.errors import ValidationError

_BASE = {
    "prestress_force_kn": 6_000.0,
    "eccentricity_mm": 600.0,
    "modulus_gpa": 35.0,
    "inertia_mm4": 2e11,
    "span_mm": 30_000.0,
    "girder_self_weight_kn_per_m": 20.0,
    "superimposed_kn_per_m": 10.0,
    "creep_coefficient": 1.0,
    "adjacent_camber_mm": 30.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return camber.camber_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_hog_and_sag_components() -> None:
    hog = camber.prestress_camber_mm(
        prestress_force_kn=6_000.0,
        eccentricity_mm=600.0,
        modulus_gpa=35.0,
        inertia_mm4=2e11,
        span_mm=30_000.0,
    )
    assert hog == 57.857
    sag = camber.dead_load_deflection_mm(
        load_kn_per_m=20.0, modulus_gpa=35.0, inertia_mm4=2e11, span_mm=30_000.0
    )
    assert sag == 30.134


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["camber_at_transfer_mm"] == 27.723
    assert answer["long_term_camber_mm"] == 40.379
    assert answer["state"] == "acceptable"
    assert _assess(adjacent_camber_mm=0.0)["state"] == "differential_camber_high"
    assert _assess(prestress_force_kn=2_000.0)["state"] == "net_sag_long_term"
    excessive = _assess(prestress_force_kn=12_000.0, adjacent_camber_mm=140.0)
    assert excessive["state"] == "camber_excessive"


def test_camber_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(creep_coefficient=9.0)
