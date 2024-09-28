"""Vehicle collision: impact energy and containment class."""

from __future__ import annotations

import pytest

from spanmark import collision


def test_impact_energy_lateral_component() -> None:
    # 1500 kg at 72 km/h square on: 0.5*1500*400/1000 = 300 kJ.
    square = collision.impact_energy_kj(vehicle_mass_kg=1500.0, speed_kmh=72.0, angle_deg=90.0)
    assert square == 300.0
    shallow = collision.impact_energy_kj(vehicle_mass_kg=1500.0, speed_kmh=72.0, angle_deg=20.0)
    assert shallow == pytest.approx(35.1, abs=0.2)


def test_pier_force_and_assessment() -> None:
    # 10000 kg at 36 km/h: 500 kJ over 0.5 m crush = 1000 kN.
    force = collision.pier_impact_force_kn(
        vehicle_mass_kg=10_000.0, speed_kmh=36.0, crush_distance_m=0.5
    )
    assert force == 1000.0
    result = collision.collision_assessment(
        vehicle_mass_kg=1500.0,
        speed_kmh=72.0,
        angle_deg=20.0,
        installed_containment="N2",
        pier_capacity_kn=500.0,
        crush_distance_m=0.5,
    )
    assert result["required_containment"] == "N1"
    assert result["state"] == "pier_deficient"


def test_required_containment_classes() -> None:
    assert collision.required_containment(50.0) == "N2"
    assert collision.required_containment(100.0) == "H1"
    assert collision.required_containment(200.0) == "H2"
    assert collision.required_containment(700.0) == "H4b"
    assert collision.required_containment(900.0) == "above_H4b"
