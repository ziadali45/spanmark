"""Overturning screening values."""

from __future__ import annotations

import pytest

from spanmark import overturning
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    sound = overturning.overturning_assessment(
        weight_kn=4000.0,
        base_width_m=6.0,
        thrust_kn=1200.0,
        thrust_height_m=3.0,
        friction_coefficient=0.6,
    )
    assert sound["state"] == "acceptable"
    assert sound["overturning_safety"] == 3.3333
    assert sound["sliding_safety"] == 2.0
    failing = overturning.overturning_assessment(
        weight_kn=2000.0,
        base_width_m=4.0,
        thrust_kn=1500.0,
        thrust_height_m=3.5,
        friction_coefficient=0.4,
    )
    assert failing["state"] == "overturning"
    assert failing["resultant_from_toe_m"] == -0.625


def test_validation() -> None:
    with pytest.raises(ValidationError):
        overturning.overturning_assessment(
            weight_kn=0.0,
            base_width_m=6.0,
            thrust_kn=1200.0,
            thrust_height_m=3.0,
            friction_coefficient=0.6,
        )


def test_sliding_resistance_adequate() -> None:
    result = overturning.sliding_resistance_balance(
        thrust_kn=400.0,
        weight_kn=1_000.0,
        friction_coefficient=0.6,
        passive_capacity_kn=200.0,
        passive_reliance_share=0.5,
        target_safety_factor=1.5,
    )
    assert result["friction_resistance_kn"] == 600.0
    assert result["credited_passive_kn"] == 100.0
    assert result["sliding_safety"] == 1.75
    assert result["resistance_deficit_kn"] == 0.0
    assert result["state"] == "sliding_resistance_adequate"


def test_sliding_held_by_passive_soil_only() -> None:
    result = overturning.sliding_resistance_balance(
        thrust_kn=400.0,
        weight_kn=500.0,
        friction_coefficient=0.6,
        passive_capacity_kn=400.0,
        passive_reliance_share=0.75,
        target_safety_factor=1.5,
    )
    assert result["friction_only_safety"] == 0.75
    assert result["sliding_safety"] == 1.5
    assert result["state"] == "sliding_held_by_passive_soil_only"
