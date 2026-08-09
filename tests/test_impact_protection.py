"""Tests for impact protection."""

import pytest

from spanmark.errors import ValidationError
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


def test_impact_energy_bands() -> None:
    high = vehicle_impact_energy(vehicle_mass_t=5.0, speed_kmh=50.0, impact_angle_deg=90.0)
    assert high["normal_impact_energy_kj"] == 482.2531
    assert high["state"] == "impact_energy_high"
    ordinary = vehicle_impact_energy(vehicle_mass_t=1.0, speed_kmh=30.0, impact_angle_deg=20.0)
    assert ordinary["state"] == "impact_energy_ordinary"
    with pytest.raises(ValidationError, match=r"impact angle must be in"):
        vehicle_impact_energy(vehicle_mass_t=1.0, speed_kmh=30.0, impact_angle_deg=0.0)


def test_pier_protection_bands() -> None:
    consider = pier_protection_warrant(
        traffic_vehicles_per_day=1000.0, pier_offset_m=3.0, design_speed_kmh=100.0
    )
    assert consider["exposure_index"] == 33333.3333
    assert consider["state"] == "protection_consider"
    adequate = pier_protection_warrant(
        traffic_vehicles_per_day=20_000.0, pier_offset_m=15.0, design_speed_kmh=100.0
    )
    assert adequate["state"] == "clear_zone_adequate"
