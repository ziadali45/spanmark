"""Expansion accommodation screening tests."""

from __future__ import annotations

import pytest

from spanmark import expansion
from spanmark.errors import ValidationError


def test_thermal_movement_and_budget() -> None:
    assert expansion.thermal_movement_mm(deck_length_m=100.0, temperature_range_c=50.0) == 60.0
    budget = expansion.movement_budget_mm(
        deck_length_m=100.0,
        temperature_range_c=50.0,
        shrinkage_microstrain=300.0,
        creep_microstrain=200.0,
    )
    assert budget["shortening_mm"] == 50.0
    assert budget["total_movement_mm"] == 110.0


def test_preset_gap_scales_with_installation_temperature() -> None:
    cold = expansion.preset_gap_mm(
        total_movement_mm=110.0,
        installation_temperature_c=-10.0,
        minimum_temperature_c=-10.0,
        maximum_temperature_c=40.0,
    )
    hot = expansion.preset_gap_mm(
        total_movement_mm=110.0,
        installation_temperature_c=40.0,
        minimum_temperature_c=-10.0,
        maximum_temperature_c=40.0,
    )
    assert cold == 0.0
    assert hot == 110.0
    with pytest.raises(ValidationError, match="must exceed"):
        expansion.preset_gap_mm(
            total_movement_mm=110.0,
            installation_temperature_c=10.0,
            minimum_temperature_c=40.0,
            maximum_temperature_c=40.0,
        )


def test_joint_capacity_states() -> None:
    result = expansion.joint_capacity_assessment(
        deck_length_m=100.0,
        temperature_range_c=50.0,
        shrinkage_microstrain=300.0,
        creep_microstrain=200.0,
        joint_capacity_mm=160.0,
    )
    assert result["state"] == "acceptable"
    over = expansion.joint_capacity_assessment(
        deck_length_m=100.0,
        temperature_range_c=50.0,
        shrinkage_microstrain=300.0,
        creep_microstrain=200.0,
        joint_capacity_mm=100.0,
    )
    assert over["state"] == "joint_over_travelled"
