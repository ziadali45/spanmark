"""Tests for orthotropic deck plate bending."""

from spanmark.orthotropic_deck import deck_plate_bending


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
    from spanmark.orthotropic_deck import rib_fatigue_cycles

    result = rib_fatigue_cycles(stress_range_mpa=71.0, axles_per_day=1000.0)
    assert result["cycles_to_failure"] == 2_000_000.0
    assert result["state"] == "rib_weld_fatigue_life_short"
