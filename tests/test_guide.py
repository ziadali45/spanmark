"""Lateral guide bearing screening."""

from __future__ import annotations

import pytest

from spanmark import guide
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "wind_load_kn": 900.0,
    "centrifugal_kn": 300.0,
    "guide_count": 4,
    "guide_capacity_kn": 500.0,
    "gap_mm": 10.0,
    "thermal_force_kn": 200.0,
    "anchor_capacity_kn": 400.0,
}


_assess = assess_with(_BASE, guide.guide_assessment)


def test_guide_force() -> None:
    force = guide.guide_force_kn(wind_load_kn=900.0, centrifugal_kn=300.0, guide_count=4)
    assert force == 300.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["guide_force_kn"] == 300.0
    assert answer["state"] == "acceptable"
    assert _assess(guide_capacity_kn=250.0)["state"] == "guide_capacity_exceeded"
    assert _assess(thermal_force_kn=500.0)["state"] == "anchor_capacity_exceeded"
    assert _assess(gap_mm=40.0)["state"] == "guide_gap_excessive"


def test_guide_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(guide_count=0)


_STOP = {
    "deck_mass_tonnes": 2_000.0,
    "acceleration_g": 0.2,
    "stop_capacity_kn": 6_000.0,
    "stop_gap_mm": 80.0,
    "thermal_movement_mm": 50.0,
    "bumper_stiffness_kn_mm": 20.0,
}


def _stop(**overrides: float) -> dict[str, object]:
    return guide.seismic_stop_assessment(**{**_STOP, **overrides})  # type: ignore[arg-type]


def test_seismic_stop_states() -> None:
    answer = _stop()
    assert answer["seismic_force_kn"] == 3_924.0
    assert answer["state"] == "acceptable"
    assert _stop(stop_gap_mm=30.0)["state"] == "stop_gap_below_thermal"
    assert _stop(stop_capacity_kn=3_000.0)["state"] == "stop_capacity_exceeded"
    assert _stop(bumper_stiffness_kn_mm=300.0)["state"] == "bumper_impact_exceeded"
    with pytest.raises(ValidationError):
        _stop(acceleration_g=3.0)


def test_guide_clearance_serviceable() -> None:
    result = guide.guide_wear_clearance(
        installed_gap_mm=5.0,
        wear_rate_mm_per_year=0.5,
        years_in_service=10.0,
        lateral_demand_mm=15.0,
        replacement_gap_mm=40.0,
    )
    assert result["current_gap_mm"] == 10.0
    assert result["wear_consumed_mm"] == 5.0
    assert result["years_to_replacement"] == 60.0
    assert result["state"] == "guide_clearance_serviceable"


def test_guide_gap_at_replacement() -> None:
    result = guide.guide_wear_clearance(
        installed_gap_mm=5.0,
        wear_rate_mm_per_year=2.0,
        years_in_service=20.0,
        lateral_demand_mm=15.0,
        replacement_gap_mm=40.0,
    )
    assert result["current_gap_mm"] == 45.0
    assert result["years_to_replacement"] == 0.0
    assert result["state"] == "guide_gap_at_replacement_threshold"
