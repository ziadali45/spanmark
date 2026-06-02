"""Tests for impact protection."""

from spanmark.impact_protection import pier_protection_warrant, vehicle_impact_energy


def test_vehicle_impact_energy() -> None:
    result = vehicle_impact_energy(vehicle_mass_t=10.0, speed_kmh=90.0, impact_angle_deg=90.0)
    assert result["normal_impact_energy_kj"] == 3125.0
    assert result["state"] == "impact_energy_severe"


def test_pier_protection_warrant() -> None:
    result = pier_protection_warrant(
        traffic_vehicles_per_day=20_000.0,
        pier_offset_m=3.0,
        design_speed_kmh=100.0,
    )
    assert result["state"] == "protection_warranted"
