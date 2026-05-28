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
