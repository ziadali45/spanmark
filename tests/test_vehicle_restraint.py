"""Tests for vehicle restraint containment energy."""

import pytest

from spanmark.errors import ValidationError
from spanmark.vehicle_restraint import impact_energy, working_width_check


def test_impact_energy_car() -> None:
    result = impact_energy(vehicle_mass_kg=1500.0, speed_kmh=100.0, impact_angle_deg=20.0)
    assert result["impact_energy_kj"] == 67.6955
    assert result["required_containment"] == "N2"


def test_impact_energy_truck() -> None:
    result = impact_energy(vehicle_mass_kg=38_000.0, speed_kmh=80.0, impact_angle_deg=20.0)
    assert result["required_containment"] is None
    assert result["state"] == "impact_beyond_highest_containment"


def test_working_width_check() -> None:
    from spanmark.vehicle_restraint import working_width_check

    result = working_width_check(
        barrier_deflection_m=1.2,
        vehicle_width_m=2.5,
        setback_to_hazard_m=2.0,
        drop_height_m=15.0,
    )
    assert result["working_width_m"] == 2.7
    assert result["state"] == "barrier_deflects_into_hazard"


def test_impact_energy_validation() -> None:
    with pytest.raises(ValidationError, match="mass must be positive"):
        impact_energy(vehicle_mass_kg=0.0, speed_kmh=100.0, impact_angle_deg=20.0)
    with pytest.raises(ValidationError, match="speed must be positive"):
        impact_energy(vehicle_mass_kg=1500.0, speed_kmh=0.0, impact_angle_deg=20.0)
    with pytest.raises(ValidationError, match=r"angle must be in"):
        impact_energy(vehicle_mass_kg=1500.0, speed_kmh=100.0, impact_angle_deg=90.0)


def test_working_width_states() -> None:
    stiff = working_width_check(
        barrier_deflection_m=0.8,
        vehicle_width_m=2.0,
        setback_to_hazard_m=3.0,
        drop_height_m=15.0,
    )
    assert stiff["working_width_m"] == 2.0
    assert stiff["margin_m"] == 1.0
    assert stiff["state"] == "high_drop_needs_stiffer_barrier"
    thin = working_width_check(
        barrier_deflection_m=0.5,
        vehicle_width_m=2.0,
        setback_to_hazard_m=1.9,
        drop_height_m=5.0,
    )
    assert thin["margin_m"] == 0.2
    assert thin["state"] == "working_width_margin_thin"
    adequate = working_width_check(
        barrier_deflection_m=0.5,
        vehicle_width_m=2.0,
        setback_to_hazard_m=3.0,
        drop_height_m=5.0,
    )
    assert adequate["margin_m"] == 1.3
    assert adequate["max_deflection_m"] == 1.8
    assert adequate["state"] == "working_width_adequate"
