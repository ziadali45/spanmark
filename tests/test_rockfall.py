"""Rockfall screening tests."""

from __future__ import annotations

from spanmark import rockfall


def test_block_energy_and_fence() -> None:
    assert rockfall.block_energy_kj(block_mass_kg=1000.0, fall_height_m=10.0) == 98.1
    result = rockfall.fence_assessment(
        block_mass_kg=1000.0,
        fall_height_m=10.0,
        fence_capacity_kj=500.0,
        fence_height_m=4.0,
        bounce_height_m=2.0,
    )
    assert result["state"] == "acceptable"
    overtopped = rockfall.fence_assessment(
        block_mass_kg=1000.0,
        fall_height_m=10.0,
        fence_capacity_kj=500.0,
        fence_height_m=3.0,
        bounce_height_m=4.0,
    )
    assert overtopped["state"] == "fence_overtopped"


def test_catch_ditch_capacity_ample() -> None:
    result = rockfall.catch_ditch_capacity(
        ditch_width_m=4.0,
        ditch_depth_m=2.0,
        ditch_length_m=100.0,
        block_volume_m3=2.0,
        events_per_year=5.0,
        cleanout_interval_years=5.0,
    )
    assert result["storage_m3"] == 400.0
    assert result["fill_m3_per_year"] == 10.0
    assert result["years_to_fill"] == 40.0
    assert result["state"] == "catch_ditch_capacity_ample"


def test_catch_ditch_fills_before_cleanout() -> None:
    result = rockfall.catch_ditch_capacity(
        ditch_width_m=4.0,
        ditch_depth_m=2.0,
        ditch_length_m=100.0,
        block_volume_m3=2.0,
        events_per_year=50.0,
        cleanout_interval_years=5.0,
    )
    assert result["years_to_fill"] == 4.0
    assert result["state"] == "ditch_fills_before_cleanout_ramp_risk"
