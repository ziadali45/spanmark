"""Pile drivability blow count screening."""

from __future__ import annotations

import pytest

from spanmark import drivability
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "hammer_energy_kj": 60.0,
    "efficiency": 0.8,
    "soil_resistance_kn": 2_400.0,
    "driving_stress_mpa": 180.0,
    "stress_limit_mpa": 250.0,
    "pile_length_m": 30.0,
    "driven_depth_m": 30.0,
}


_assess = assess_with(_BASE, drivability.drivability_assessment)


def test_blow_count() -> None:
    blows = drivability.blow_count_per_m(
        hammer_energy_kj=60.0, efficiency=0.8, soil_resistance_kn=2_400.0
    )
    assert blows == 50.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["blow_count_per_m"] == 50.0
    assert answer["state"] == "acceptable"
    assert _assess(driving_stress_mpa=300.0)["state"] == "driving_stress_exceeded"
    assert _assess(soil_resistance_kn=20_000.0)["state"] == "practical_refusal"
    assert _assess(driven_depth_m=24.0)["state"] == "pile_not_at_depth"


def test_drivability_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(efficiency=1.5)


def test_pile_setup_capacity_adequate() -> None:
    result = drivability.pile_setup_capacity(
        initial_capacity_kn=1_000.0,
        setup_factor_per_log_cycle=0.3,
        days_since_driving=100.0,
        required_capacity_kn=1_200.0,
    )
    assert result["setup_capacity_kn"] == 1_600.0
    assert result["capacity_gain_share"] == 0.6
    assert result["capacity_to_required_ratio"] == 1.3333
    assert result["state"] == "setup_capacity_adequate"


def test_pile_setup_capacity_still_short() -> None:
    result = drivability.pile_setup_capacity(
        initial_capacity_kn=1_000.0,
        setup_factor_per_log_cycle=0.3,
        days_since_driving=10.0,
        required_capacity_kn=1_500.0,
    )
    assert result["setup_capacity_kn"] == 1_300.0
    assert result["state"] == "setup_capacity_still_short"


def test_pile_setup_validation() -> None:
    with pytest.raises(ValidationError):
        drivability.pile_setup_capacity(
            initial_capacity_kn=1_000.0,
            setup_factor_per_log_cycle=0.3,
            days_since_driving=0.0,
            required_capacity_kn=1_200.0,
        )
