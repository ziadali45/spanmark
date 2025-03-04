"""Integral abutment movement and earth pressure screening."""

from __future__ import annotations

import pytest

from spanmark import integral
from spanmark.errors import ValidationError

_BASE = {
    "deck_length_m": 120.0,
    "temperature_range_c": 40.0,
    "expansion_per_c": 0.000012,
    "soil_unit_weight_kn_m3": 19.0,
    "wall_height_m": 4.0,
    "friction_angle_deg": 30.0,
    "wall_capacity_kpa": 300.0,
    "pile_diameter_mm": 600.0,
    "pile_flexible_length_m": 6.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return integral.integral_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_movement_and_passive_pressure() -> None:
    movement = integral.thermal_movement_mm(
        deck_length_m=120.0, temperature_range_c=40.0, expansion_per_c=0.000012
    )
    assert movement == 28.8
    pressure = integral.passive_pressure_kpa(
        soil_unit_weight_kn_m3=19.0, wall_height_m=4.0, friction_angle_deg=30.0
    )
    assert pressure == 228.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["pile_bending_strain"] == 0.00144
    assert answer["state"] == "acceptable"
    assert _assess(deck_length_m=200.0)["state"] == "movement_excessive"
    assert _assess(wall_capacity_kpa=200.0)["state"] == "passive_pressure_exceeded"
    assert _assess(pile_flexible_length_m=3.0)["state"] == "pile_bending_yield"


def test_integral_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(friction_angle_deg=80.0)


_RATCHET = {
    "cycles": 50,
    "movement_per_cycle_mm": 20.0,
    "densification_share": 0.2,
    "void_depth_mm": 30.0,
    "slab_length_m": 6.0,
    "settlement_limit_mm": 50.0,
}


def _ratchet(**overrides: float) -> dict[str, object]:
    return integral.ratcheting_soil_assessment(**{**_RATCHET, **overrides})  # type: ignore[arg-type]


def test_ratcheting_soil_states() -> None:
    answer = _ratchet()
    assert answer["accumulated_movement_mm"] == 200.0
    assert answer["state"] == "acceptable"
    assert _ratchet(void_depth_mm=80.0)["state"] == "void_settlement_excessive"
    assert _ratchet(cycles=500)["state"] == "ratcheting_accumulation_high"
    dense = _ratchet(densification_share=0.7, cycles=5)
    assert dense["state"] == "densification_share_high"
    with pytest.raises(ValidationError):
        _ratchet(cycles=-1)
