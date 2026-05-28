"""Tests for noise assessment."""

from spanmark.noise_assessment import combined_noise_level, distance_attenuation


def test_combined_noise_level() -> None:
    result = combined_noise_level(source_levels_db=[60.0, 60.0])
    assert result["combined_level_db"] == 63.0103
    assert result["state"] == "noise_elevated"


def test_distance_attenuation() -> None:
    result = distance_attenuation(
        level_at_reference_db=70.0,
        reference_distance_m=10.0,
        receptor_distance_m=40.0,
    )
    assert result["receptor_level_db"] == 63.9794
