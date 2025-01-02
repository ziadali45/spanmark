"""Vessel berthing energy and fender screening."""

from __future__ import annotations

import pytest

from spanmark import berthing
from spanmark.errors import ValidationError

_BASE = {
    "displacement_t": 20_000.0,
    "approach_velocity_m_s": 0.15,
    "added_mass_factor": 1.8,
    "eccentricity_factor": 0.7,
    "abnormal_factor": 1.75,
    "fender_capacity_kj": 800.0,
    "fender_deflection_mm": 600.0,
    "rated_deflection_mm": 1_000.0,
    "reaction_kn": 1_200.0,
    "pier_capacity_kn": 2_000.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return berthing.berthing_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_berthing_energy() -> None:
    energy = berthing.berthing_energy_kj(
        displacement_t=20_000.0,
        approach_velocity_m_s=0.15,
        added_mass_factor=1.8,
        eccentricity_factor=0.7,
    )
    assert energy == 283.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["design_energy_kj"] == 496.125
    assert answer["state"] == "acceptable"
    assert _assess(fender_capacity_kj=400.0)["state"] == "fender_energy_exceeded"
    assert _assess(reaction_kn=2_500.0)["state"] == "pier_reaction_exceeded"
    assert _assess(fender_deflection_mm=900.0)["state"] == "deflection_reserve_low"


def test_berthing_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(eccentricity_factor=2.0)
