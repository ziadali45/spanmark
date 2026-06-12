"""Tests for cycle infrastructure."""

from spanmark.cycle_infrastructure import cycle_track_width, gradient_energy


def test_cycle_track_width() -> None:
    result = cycle_track_width(peak_cycles_per_hour=200.0)
    assert result["cycle_track_width_m"] == 3.0


def test_gradient_energy() -> None:
    result = gradient_energy(rise_m=5.0, ramp_length_m=100.0)
    assert result["gradient_share"] == 0.05
    assert result["state"] == "gradient_demanding"
