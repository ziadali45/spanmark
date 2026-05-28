"""Tests for CUSUM change detection."""

from spanmark.change_detection import cusum_shift


def test_cusum_shift_upward() -> None:
    result = cusum_shift(
        readings=[10.0, 10.1, 9.9, 12.0, 12.2, 12.1, 12.3],
        baseline_mean=10.0,
        allowance=0.5,
        decision_interval=3.0,
    )
    assert result["state"] == "shift_detected_upward"
    assert result["crossing_index"] is not None


def test_cusum_no_shift() -> None:
    result = cusum_shift(
        readings=[10.0, 10.2, 9.8, 10.1, 9.9],
        baseline_mean=10.0,
        allowance=0.5,
        decision_interval=3.0,
    )
    assert result["state"] == "no_shift_detected"
