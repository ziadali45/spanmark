"""Tests for vehicle restraint containment energy."""

from spanmark.vehicle_restraint import impact_energy


def test_impact_energy_car() -> None:
    result = impact_energy(vehicle_mass_kg=1500.0, speed_kmh=100.0, impact_angle_deg=20.0)
    assert result["impact_energy_kj"] == 67.6955
    assert result["required_containment"] == "N2"


def test_impact_energy_truck() -> None:
    result = impact_energy(vehicle_mass_kg=38_000.0, speed_kmh=80.0, impact_angle_deg=20.0)
    assert result["required_containment"] is None
    assert result["state"] == "impact_beyond_highest_containment"
