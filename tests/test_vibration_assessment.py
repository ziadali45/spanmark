"""Tests for vibration assessment."""

from spanmark.vibration_assessment import pedestrian_acceleration, tuned_mass_damper


def test_pedestrian_acceleration() -> None:
    result = pedestrian_acceleration(
        span_m=80.0,
        deck_mass_kg=200_000.0,
        natural_frequency_hz=1.8,
        pedestrians=100,
    )
    assert result["synchronised_pedestrians"] == 10.0
    assert result["frequency_in_sensitive_band"] is True


def test_tuned_mass_damper() -> None:
    result = tuned_mass_damper(modal_mass_kg=100_000.0, natural_frequency_hz=2.0)
    assert result["damper_mass_kg"] == 2000.0
    assert result["added_damping_ratio"] > 0.0
