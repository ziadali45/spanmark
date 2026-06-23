"""Tests for modal testing."""

from spanmark.modal_testing import damping_estimate, frequency_shift


def test_frequency_shift() -> None:
    result = frequency_shift(baseline_frequency_hz=5.0, current_frequency_hz=4.7)
    assert result["frequency_shift_share"] == -0.06
    assert result["state"] == "frequency_drop_investigate_damage"


def test_damping_estimate() -> None:
    result = damping_estimate(peak_amplitudes=[10.0, 9.0, 8.1])
    assert result["damping_ratio"] > 0.0
    assert result["state"] == "damping_typical"
