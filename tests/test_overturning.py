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
