"""Crash cushion energy and deceleration screening."""

from __future__ import annotations

import pytest

from spanmark import crash_cushion
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "mass_kg": 2_000.0,
    "speed_kmh": 100.0,
    "stroke_m": 6.0,
    "energy_capacity_kj": 1_000.0,
    "backup_width_m": 2.4,
    "hazard_width_m": 2.0,
    "redirective": 1.0,
}


_assess = assess_with(_BASE, crash_cushion.crash_cushion_assessment)


def test_energy_and_deceleration() -> None:
    assert crash_cushion.kinetic_energy_kj(mass_kg=2_000.0, speed_kmh=100.0) == 771.6049
    deceleration = crash_cushion.average_deceleration_g(speed_kmh=100.0, stroke_m=6.0)
    assert deceleration == 6.5546


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["kinetic_energy_kj"] == 771.6049
    assert answer["state"] == "acceptable"
    assert _assess(energy_capacity_kj=500.0)["state"] == "energy_capacity_exceeded"
    assert _assess(backup_width_m=1.5)["state"] == "hazard_wider_than_backup"
    assert _assess(stroke_m=2.0)["state"] == "deceleration_high"
    assert _assess(redirective=0.0)["state"] == "not_redirective"


def test_crash_cushion_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(redirective=2.0)


def test_cushion_test_level_adequate() -> None:
    result = crash_cushion.test_level_adequacy(
        posted_speed_kmh=90.0,
        certified_level="TL3",
        stroke_m=4.0,
        heavy_vehicle_share=0.1,
        years_since_installation=5.0,
        cartridges_damaged_share=0.0,
    )
    assert result["certified_speed_kmh"] == 100.0
    assert result["energy_ratio_posted_to_certified"] == 0.81
    assert result["required_stroke_m"] == 2.655
    assert result["state"] == "cushion_test_level_adequate"


def test_cushion_underrated_for_posted_speed() -> None:
    result = crash_cushion.test_level_adequacy(
        posted_speed_kmh=100.0,
        certified_level="TL2",
        stroke_m=4.0,
        heavy_vehicle_share=0.1,
        years_since_installation=5.0,
        cartridges_damaged_share=0.0,
    )
    assert result["energy_ratio_posted_to_certified"] == 2.0408
    assert result["state"] == "cushion_underrated_for_posted_speed"
