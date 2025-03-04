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
