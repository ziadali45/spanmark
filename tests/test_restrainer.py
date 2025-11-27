"""Restrainer cable slack and strain screening."""

from __future__ import annotations

import pytest

from spanmark import restrainer
from spanmark.errors import ValidationError

_BASE = {
    "displacement_mm": 250.0,
    "slack_mm": 50.0,
    "cable_length_mm": 8_000.0,
    "ultimate_strain": 0.04,
    "cable_capacity_kn": 900.0,
    "anchor_capacity_kn": 1_100.0,
    "thermal_movement_mm": 40.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return restrainer.restrainer_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_cable_strain() -> None:
    strain = restrainer.cable_strain(displacement_mm=250.0, slack_mm=50.0, cable_length_mm=8_000.0)
    assert strain == 0.025


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["strain_share"] == 0.625
    assert answer["state"] == "acceptable"
    assert _assess(slack_mm=30.0)["state"] == "slack_below_thermal_movement"
    assert _assess(displacement_mm=500.0)["state"] == "cable_strain_exceeded"
    assert _assess(anchor_capacity_kn=700.0)["state"] == "anchor_weaker_than_cable"
    assert _assess(displacement_mm=330.0)["state"] == "strain_share_high"


def test_restrainer_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(displacement_mm=-1.0)


def test_restrainer_energy_adequate() -> None:
    result = restrainer.restrainer_energy_absorption(
        cable_stiffness_kn_mm=10.0,
        displacement_mm=150.0,
        slack_mm=50.0,
        cable_capacity_kn=1_500.0,
        demand_energy_kj=150.0,
        cable_count=4,
    )
    assert result["stretch_mm"] == 100.0
    assert result["peak_force_per_cable_kn"] == 1_000.0
    assert result["total_energy_kj"] == 200.0
    assert result["energy_ratio"] == 1.3333
    assert result["state"] == "restrainer_energy_adequate"


def test_restrainer_energy_below_demand() -> None:
    result = restrainer.restrainer_energy_absorption(
        cable_stiffness_kn_mm=10.0,
        displacement_mm=150.0,
        slack_mm=50.0,
        cable_capacity_kn=1_500.0,
        demand_energy_kj=300.0,
        cable_count=4,
    )
    assert result["state"] == "energy_absorption_below_demand"
