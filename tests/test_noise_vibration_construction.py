"""Tests for construction noise and vibration."""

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
