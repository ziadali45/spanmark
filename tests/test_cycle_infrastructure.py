"""Tests for cycle infrastructure."""

import pytest

from spanmark.cycle_infrastructure import cycle_track_width, gradient_energy
from spanmark.errors import ValidationError


def test_cycle_track_width() -> None:
    result = cycle_track_width(peak_cycles_per_hour=200.0)
    assert result["cycle_track_width_m"] == 3.0


def test_gradient_energy() -> None:
    result = gradient_energy(rise_m=5.0, ramp_length_m=100.0)
    assert result["gradient_share"] == 0.05
    assert result["state"] == "gradient_demanding"


def test_cycle_track_width_bands() -> None:
    busy = cycle_track_width(peak_cycles_per_hour=400.0)
    assert busy["cycle_track_width_m"] == 3.5
    quiet = cycle_track_width(peak_cycles_per_hour=100.0)
    assert quiet["cycle_track_width_m"] == 2.5
    minimal = cycle_track_width(peak_cycles_per_hour=20.0)
    assert minimal["cycle_track_width_m"] == 2.0
    one_way = cycle_track_width(peak_cycles_per_hour=20.0, two_way=False)
    assert one_way["cycle_track_width_m"] == 1.5
    shared = cycle_track_width(peak_cycles_per_hour=200.0, pedestrian_flow_per_hour=100.0)
    assert shared["state"] == "shared_use_wide_track_needed"
    assert shared["shared_width_m"] == 4.5
    segregated = cycle_track_width(peak_cycles_per_hour=200.0, pedestrian_flow_per_hour=300.0)
    assert segregated["state"] == "segregation_required_not_shared"
    with pytest.raises(ValidationError, match="must not be negative"):
        cycle_track_width(peak_cycles_per_hour=200.0, pedestrian_flow_per_hour=-1.0)


def test_gradient_energy_bands() -> None:
    steep = gradient_energy(rise_m=8.0, ramp_length_m=100.0)
    assert steep["gradient_share"] == 0.08
    assert steep["state"] == "gradient_too_steep_for_cycling"
    assert steep["climbing_energy_kj"] == 6.6708
    gentle = gradient_energy(rise_m=2.0, ramp_length_m=100.0)
    assert gentle["gradient_share"] == 0.02
    assert gentle["state"] == "gradient_comfortable"
