"""Anchorage screening tests."""

from __future__ import annotations

from spanmark import anchorage


def test_bearing_and_bursting() -> None:
    bearing = anchorage.anchor_bearing_stress_mpa(cable_force_kn=2000.0, plate_area_mm2=100_000.0)
    assert bearing == 20.0
    bursting = anchorage.bursting_force_kn(
        cable_force_kn=2000.0, plate_width_mm=400.0, section_width_mm=1000.0
    )
    assert bursting == 300.0


def test_anchorage_states() -> None:
    result = anchorage.anchorage_assessment(
        cable_force_kn=2000.0,
        plate_area_mm2=100_000.0,
        plate_width_mm=400.0,
        section_width_mm=1000.0,
        concrete_strength_mpa=40.0,
    )
    assert result["state"] == "acceptable"
    over = anchorage.anchorage_assessment(
        cable_force_kn=6000.0,
        plate_area_mm2=100_000.0,
        plate_width_mm=400.0,
        section_width_mm=1000.0,
        concrete_strength_mpa=40.0,
    )
    assert over["state"] == "bearing_overstressed"
