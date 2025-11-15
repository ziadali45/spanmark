"""Parapet screening tests."""

from __future__ import annotations

from spanmark import parapet


def test_parapet_states() -> None:
    result = parapet.parapet_assessment(
        use="cycle", height_m=1.4, largest_opening_mm=90.0, horizontal_rails=1
    )
    assert result["required_height_m"] == 1.4
    assert result["state"] == "acceptable"
    low = parapet.parapet_assessment(
        use="cycle", height_m=1.1, largest_opening_mm=90.0, horizontal_rails=1
    )
    assert low["state"] == "parapet_too_low"
    wide = parapet.parapet_assessment(
        use="pedestrian", height_m=1.2, largest_opening_mm=150.0, horizontal_rails=1
    )
    assert wide["state"] == "openings_too_wide"


def test_parapet_contains_vehicle() -> None:
    result = parapet.parapet_vehicle_containment(
        vehicle_mass_kg=1_500.0,
        speed_kmh=50.0,
        impact_angle_deg=15.0,
        parapet_capacity_kn=100.0,
        deflection_m=0.5,
        working_width_m=1.0,
    )
    assert result["lateral_speed_m_s"] == 3.5947
    assert result["impact_energy_kj"] == 9.691
    assert result["mean_force_kn"] == 19.383
    assert result["containment_utilisation"] == 0.1938
    assert result["state"] == "parapet_contains_vehicle"


def test_parapet_containment_exceeded() -> None:
    result = parapet.parapet_vehicle_containment(
        vehicle_mass_kg=10_000.0,
        speed_kmh=80.0,
        impact_angle_deg=20.0,
        parapet_capacity_kn=100.0,
        deflection_m=0.5,
        working_width_m=1.0,
    )
    assert result["state"] == "parapet_containment_exceeded"
