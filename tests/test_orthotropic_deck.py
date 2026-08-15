"""Tests for orthotropic deck plate bending."""

from spanmark.orthotropic_deck import deck_plate_bending, rib_fatigue_cycles


def test_deck_plate_bending() -> None:
    result = deck_plate_bending(
        wheel_load_kn=50.0,
        rib_spacing_mm=300.0,
        deck_plate_thickness_mm=16.0,
    )
    assert result["effective_width_mm"] == 432.0
    assert result["span_to_thickness"] == 18.75
    assert result["bending_stress_mpa"] > 0.0


def test_rib_fatigue_cycles() -> None:
    result = rib_fatigue_cycles(stress_range_mpa=71.0, axles_per_day=1000.0)
    assert result["cycles_to_failure"] == 2_000_000.0
    assert result["state"] == "rib_weld_fatigue_life_short"


def test_deck_plate_bending_bands() -> None:
    critical = deck_plate_bending(
        wheel_load_kn=100.0, rib_spacing_mm=300.0, deck_plate_thickness_mm=12.0
    )
    assert critical["bending_stress_mpa"] > 120.0
    assert critical["state"] == "deck_plate_stress_fatigue_critical"
    high = deck_plate_bending(
        wheel_load_kn=50.0, rib_spacing_mm=300.0, deck_plate_thickness_mm=16.0
    )
    assert 80.0 < high["bending_stress_mpa"] < 120.0
    assert high["state"] == "deck_plate_stress_high"
    ordinary = deck_plate_bending(
        wheel_load_kn=25.0, rib_spacing_mm=200.0, deck_plate_thickness_mm=20.0
    )
    assert ordinary["bending_stress_mpa"] < 80.0
    assert ordinary["state"] == "deck_plate_stress_ordinary"


def test_rib_fatigue_bands() -> None:
    within = rib_fatigue_cycles(stress_range_mpa=40.0, axles_per_day=500.0)
    assert 25.0 < within["years_of_life"] < 75.0
    assert within["state"] == "rib_weld_fatigue_life_within_design"
    ample = rib_fatigue_cycles(stress_range_mpa=40.0, axles_per_day=200.0)
    assert ample["years_of_life"] > 75.0
    assert ample["state"] == "rib_weld_fatigue_life_ample"
