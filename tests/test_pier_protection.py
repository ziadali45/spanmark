"""Tests for pier vessel collision protection."""

import pytest

from spanmark.errors import ValidationError
from spanmark.pier_protection import fender_deflection, vessel_collision_energy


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


def test_fender_deflection() -> None:
    result = fender_deflection(
        collision_energy_mj=24.75,
        fender_stiffness_mn_per_m=50.0,
        available_deflection_m=1.2,
    )
    assert result["required_deflection_m"] == 0.995
    assert result["state"] == "fender_deflection_margin_thin"


def test_collision_energy_bands() -> None:
    island = vessel_collision_energy(vessel_displacement_t=20_000.0, speed_ms=3.0)
    assert island["collision_energy_mj"] == 99.0
    assert island["state"] == "artificial_island_or_large_dolphin"
    sacrificial = vessel_collision_energy(vessel_displacement_t=500.0, speed_ms=2.0)
    assert sacrificial["collision_energy_mj"] == 1.1
    assert sacrificial["state"] == "sacrificial_fender_piles"
    with pytest.raises(ValidationError, match=r"impact angle must be in"):
        vessel_collision_energy(vessel_displacement_t=500.0, speed_ms=2.0, impact_angle_deg=0.0)
    with pytest.raises(ValidationError, match="hydrodynamic factor"):
        vessel_collision_energy(vessel_displacement_t=500.0, speed_ms=2.0, hydrodynamic_factor=0.9)


def test_fender_deflection_bands() -> None:
    bottoms = fender_deflection(
        collision_energy_mj=24.75, fender_stiffness_mn_per_m=50.0, available_deflection_m=0.5
    )
    assert bottoms["required_deflection_m"] == 0.995
    assert bottoms["deflection_margin_m"] == -0.495
    assert bottoms["state"] == "fender_bottoms_out_before_absorbing_energy"
    absorbs = fender_deflection(
        collision_energy_mj=24.75, fender_stiffness_mn_per_m=50.0, available_deflection_m=2.0
    )
    assert absorbs["deflection_margin_m"] == 1.005
    assert absorbs["state"] == "fender_absorbs_collision"
