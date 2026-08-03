"""Tests for modal testing."""

import pytest

from spanmark.errors import ValidationError
from spanmark.modal_testing import damping_estimate, frequency_shift


def test_frequency_shift() -> None:
    result = frequency_shift(baseline_frequency_hz=5.0, current_frequency_hz=4.7)
    assert result["frequency_shift_share"] == -0.06
    assert result["state"] == "frequency_drop_investigate_damage"


def test_damping_estimate() -> None:
    result = damping_estimate(peak_amplitudes=[10.0, 9.0, 8.1])
    assert result["damping_ratio"] > 0.0
    assert result["state"] == "damping_typical"


def test_frequency_shift_bands() -> None:
    monitor = frequency_shift(baseline_frequency_hz=5.0, current_frequency_hz=4.85)
    assert monitor["frequency_shift_share"] == -0.03
    assert monitor["stiffness_change_share"] == -0.0591
    assert monitor["state"] == "frequency_drop_monitor"
    stable = frequency_shift(baseline_frequency_hz=5.0, current_frequency_hz=4.95)
    assert stable["frequency_shift_share"] == -0.01
    assert stable["state"] == "frequency_stable"


def test_damping_estimate_bands() -> None:
    very_low = damping_estimate(peak_amplitudes=[10.0, 9.9])
    assert very_low["logarithmic_decrement"] == 0.0101
    assert very_low["state"] == "damping_very_low_vibration_risk"
    high = damping_estimate(peak_amplitudes=[10.0, 5.0])
    assert high["logarithmic_decrement"] == 0.6931
    assert high["state"] == "damping_high"
    with pytest.raises(ValidationError, match="at least two peaks"):
        damping_estimate(peak_amplitudes=[10.0])
    with pytest.raises(ValidationError, match="peaks must be positive"):
        damping_estimate(peak_amplitudes=[10.0, 0.0])
