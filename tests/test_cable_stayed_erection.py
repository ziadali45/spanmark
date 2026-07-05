"""Tests for cable-stayed erection."""

from spanmark.cable_stayed_erection import deck_profile_error, stay_force_adjustment


def test_stay_force_adjustment() -> None:
    result = stay_force_adjustment(
        current_force_kn=4000.0,
        target_force_kn=4200.0,
        stay_area_mm2=5000.0,
        stay_length_m=100.0,
    )
    assert result["force_change_kn"] == 200.0
    assert result["adjustment_mm"] > 0.0


def test_deck_profile_error() -> None:
    result = deck_profile_error(
        measured_levels_mm=[100.0, 102.0, 99.0],
        design_levels_mm=[100.0, 100.0, 100.0],
    )
    assert result["maximum_error_mm"] == 2.0
    assert result["state"] == "profile_within_tolerance"
