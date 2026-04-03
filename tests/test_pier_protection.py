"""Tests for pier vessel collision protection."""

from spanmark.pier_protection import vessel_collision_energy


def test_vessel_collision_energy() -> None:
    result = vessel_collision_energy(vessel_displacement_t=5000.0, speed_ms=3.0)
    assert result["collision_energy_mj"] == 24.75
    assert result["state"] == "pile_dolphin_cluster"


def test_vessel_collision_glancing() -> None:
    result = vessel_collision_energy(
        vessel_displacement_t=5000.0,
        speed_ms=3.0,
        impact_angle_deg=30.0,
    )
    assert result["collision_energy_mj"] == 6.1875
    assert result["state"] == "fender_system"
