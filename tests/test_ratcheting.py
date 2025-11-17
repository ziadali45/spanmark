"""Soil ratcheting pressure screening."""

from __future__ import annotations

import pytest

from spanmark import ratcheting
from spanmark.errors import ValidationError

_BASE = {
    "at_rest_kpa": 60.0,
    "cycles": 1_000,
    "growth_per_cycle": 0.0005,
    "passive_capacity_kpa": 300.0,
    "displacement_mm": 30.0,
    "relief_share": 0.4,
}


def _assess(**overrides: float) -> dict[str, object]:
    return ratcheting.ratcheting_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_ratcheted_pressure() -> None:
    pressure = ratcheting.ratcheted_pressure_kpa(
        at_rest_kpa=60.0, cycles=1_000, growth_per_cycle=0.0005
    )
    assert pressure == 98.9109


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["effective_pressure_kpa"] == 59.3465
    assert answer["state"] == "acceptable"
    assert _assess(passive_capacity_kpa=50.0)["state"] == "passive_capacity_exceeded"
    high = _assess(cycles=3_000, relief_share=0.0)
    assert high["state"] == "pressure_ratcheted_high"
    low = _assess(displacement_mm=80.0, relief_share=0.1)
    assert low["state"] == "relief_provision_low"


def test_ratcheting_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(growth_per_cycle=0.5)


def test_relief_layer_sized() -> None:
    result = ratcheting.relief_layer_sizing(
        cyclic_displacement_mm=30.0,
        allowable_strain_share=0.3,
        provided_thickness_mm=150.0,
        cycles_per_year=365,
        design_years=100,
    )
    assert result["required_thickness_mm"] == 100.0
    assert result["thickness_utilisation"] == 0.6667
    assert result["design_cycles"] == 36_500
    assert result["state"] == "relief_layer_sized"


def test_relief_layer_too_thin() -> None:
    result = ratcheting.relief_layer_sizing(
        cyclic_displacement_mm=30.0,
        allowable_strain_share=0.3,
        provided_thickness_mm=80.0,
        cycles_per_year=365,
        design_years=100,
    )
    assert result["thickness_utilisation"] == 1.25
    assert result["state"] == "relief_layer_too_thin_bottoms_out"


def test_relief_layer_validation() -> None:
    with pytest.raises(ValidationError):
        ratcheting.relief_layer_sizing(
            cyclic_displacement_mm=30.0,
            allowable_strain_share=0.0,
            provided_thickness_mm=150.0,
            cycles_per_year=365,
            design_years=100,
        )
