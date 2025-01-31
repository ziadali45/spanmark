"""Galvanic anode mass screening."""

from __future__ import annotations

import pytest

from spanmark import anode
from spanmark.errors import ValidationError

_BASE = {
    "current_demand_a": 12.0,
    "design_life_years": 25.0,
    "capacity_ah_kg": 1_100.0,
    "utilisation": 0.85,
    "installed_mass_kg": 3_000.0,
    "anode_count": 20,
    "output_per_anode_a": 1.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return anode.anode_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_required_mass() -> None:
    mass = anode.required_mass_kg(
        current_demand_a=12.0,
        design_life_years=25.0,
        capacity_ah_kg=1_100.0,
        utilisation=0.85,
    )
    assert mass == 2_812.6203


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["total_output_a"] == 20.0
    assert answer["state"] == "acceptable"
    assert _assess(installed_mass_kg=2_000.0)["state"] == "anode_mass_insufficient"
    assert _assess(anode_count=8)["state"] == "current_output_insufficient"
    assert _assess(utilisation=0.95)["state"] == "utilisation_assumed_high"


def test_anode_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(anode_count=0)
