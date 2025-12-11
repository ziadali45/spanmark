"""Wind uplift screening values."""

from __future__ import annotations

import pytest

from spanmark import wind_uplift
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    sound = wind_uplift.wind_uplift_assessment(
        wind_m_s=40.0,
        deck_area_m2=1_000.0,
        lift_coefficient=0.8,
        dead_weight_kn=5_000.0,
        restraint_capacity_kn=1_000.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["uplift_kn"] == 784.0
    lifting = wind_uplift.wind_uplift_assessment(
        wind_m_s=60.0,
        deck_area_m2=1_000.0,
        lift_coefficient=1.2,
        dead_weight_kn=1_500.0,
        restraint_capacity_kn=500.0,
    )
    assert lifting["state"] == "deck_lifts"
    assert lifting["uplift_safety"] == 0.7559


def test_validation() -> None:
    with pytest.raises(ValidationError):
        wind_uplift.wind_uplift_assessment(
            wind_m_s=0.0,
            deck_area_m2=1_000.0,
            lift_coefficient=0.8,
            dead_weight_kn=5_000.0,
            restraint_capacity_kn=1_000.0,
        )


def test_hold_down_spacing_workable() -> None:
    result = wind_uplift.hold_down_spacing(
        uplift_kn_per_m=10.0,
        hold_down_capacity_kn=100.0,
        deck_length_m=120.0,
        safety_factor=1.5,
    )
    assert result["max_spacing_m"] == 6.6667
    assert result["hold_down_count"] == 19
    assert result["total_capacity_kn"] == 1_900.0
    assert result["factored_uplift_kn"] == 1_800.0
    assert result["state"] == "hold_down_spacing_workable"


def test_hold_downs_too_dense() -> None:
    result = wind_uplift.hold_down_spacing(
        uplift_kn_per_m=40.0,
        hold_down_capacity_kn=100.0,
        deck_length_m=120.0,
        safety_factor=1.5,
    )
    assert result["max_spacing_m"] == 1.6667
    assert result["state"] == "hold_downs_too_dense_to_build"


def test_hold_down_spacing_validation() -> None:
    with pytest.raises(ValidationError):
        wind_uplift.hold_down_spacing(
            uplift_kn_per_m=10.0,
            hold_down_capacity_kn=100.0,
            deck_length_m=120.0,
            safety_factor=0.5,
        )
