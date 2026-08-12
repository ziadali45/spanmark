"""Tests for construction noise and vibration."""

import pytest

from spanmark.errors import ValidationError
from spanmark.noise_vibration_construction import noise_at_receptor, vibration_damage_risk


def test_noise_at_receptor() -> None:
    result = noise_at_receptor(source_level_db=90.0, distance_m=100.0)
    assert result["attenuation_db"] == 20.0
    assert result["receptor_level_db"] == 70.0


def test_vibration_damage_risk() -> None:
    result = vibration_damage_risk(
        peak_particle_velocity_mm_s=8.0,
        building_type="historic",
    )
    assert result["state"] == "vibration_damage_risk_stop_and_review"


def test_noise_at_receptor_bands() -> None:
    exceeds = noise_at_receptor(source_level_db=90.0, distance_m=20.0)
    assert exceeds["receptor_level_db"] == 83.9794
    assert exceeds["state"] == "noise_exceeds_limit_mitigate"
    noticeable = noise_at_receptor(source_level_db=90.0, distance_m=100.0)
    assert noticeable["state"] == "noise_noticeable_monitor"
    acceptable = noise_at_receptor(source_level_db=90.0, distance_m=1000.0)
    assert acceptable["receptor_level_db"] == 50.0
    assert acceptable["state"] == "noise_acceptable"


def test_vibration_risk_bands() -> None:
    approaching = vibration_damage_risk(peak_particle_velocity_mm_s=12.0)
    assert approaching["limit_mm_s"] == 15.0
    assert approaching["utilisation"] == 0.8
    assert approaching["state"] == "vibration_approaching_limit_monitor"
    within = vibration_damage_risk(peak_particle_velocity_mm_s=5.0)
    assert within["utilisation"] == 0.3333
    assert within["state"] == "vibration_within_limits"
    with pytest.raises(ValidationError, match="unknown building type"):
        vibration_damage_risk(peak_particle_velocity_mm_s=5.0, building_type="castle")
