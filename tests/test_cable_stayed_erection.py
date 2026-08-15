"""Tests for cable-stayed erection."""

import pytest

from spanmark.cable_stayed_erection import deck_profile_error, stay_force_adjustment
from spanmark.errors import ValidationError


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


def _adjust(target: float) -> dict:
    return stay_force_adjustment(
        current_force_kn=4000.0, target_force_kn=target, stay_area_mm2=5000.0, stay_length_m=100.0
    )


def test_stay_adjustment_bands() -> None:
    large = _adjust(6000.0)
    assert large["adjustment_mm"] == 205.1282
    assert large["state"] == "adjustment_large_rejack_required"
    shim = _adjust(4500.0)
    assert shim["adjustment_mm"] == 51.2821
    assert shim["state"] == "adjustment_shim_stack"
    fine = _adjust(4100.0)
    assert fine["adjustment_mm"] == 10.2564
    assert fine["state"] == "adjustment_fine_tuning"


def test_deck_profile_bands() -> None:
    large = deck_profile_error(measured_levels_mm=[160.0], design_levels_mm=[100.0])
    assert large["maximum_error_mm"] == 60.0
    assert large["rms_error_mm"] == 60.0
    assert large["state"] == "profile_error_large_correct_stays"
    moderate = deck_profile_error(measured_levels_mm=[130.0], design_levels_mm=[100.0])
    assert moderate["maximum_error_mm"] == 30.0
    assert moderate["state"] == "profile_error_moderate"
    with pytest.raises(ValidationError, match="must match"):
        deck_profile_error(measured_levels_mm=[100.0], design_levels_mm=[100.0, 101.0])
