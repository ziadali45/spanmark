"""Tests for vibration assessment."""

import pytest

from spanmark.errors import ValidationError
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


def _accel(mass: float) -> dict:
    return pedestrian_acceleration(
        span_m=80.0, deck_mass_kg=mass, natural_frequency_hz=1.8, pedestrians=100
    )


def test_pedestrian_acceleration_bands() -> None:
    unacceptable = _accel(200_000.0)
    assert unacceptable["peak_acceleration_m_s2"] == 2.8
    assert unacceptable["state"] == "vibration_unacceptable_damping_required"
    disturbing = _accel(400_000.0)
    assert disturbing["peak_acceleration_m_s2"] == 1.4
    assert disturbing["state"] == "vibration_disturbing"
    perceptible = _accel(800_000.0)
    assert perceptible["peak_acceleration_m_s2"] == 0.7
    assert perceptible["state"] == "vibration_perceptible"
    comfortable = _accel(2_000_000.0)
    assert comfortable["peak_acceleration_m_s2"] == 0.28
    assert comfortable["state"] == "vibration_comfortable"
    with pytest.raises(ValidationError, match="at least one pedestrian"):
        pedestrian_acceleration(
            span_m=80.0, deck_mass_kg=200_000.0, natural_frequency_hz=1.8, pedestrians=0
        )
