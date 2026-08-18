"""Tests for steel fabrication."""

import pytest

from spanmark.errors import ValidationError
from spanmark.steel_fabrication import tolerance_stack, weld_volume


def test_weld_volume() -> None:
    result = weld_volume(weld_length_m=10.0, leg_size_mm=10.0)
    assert result["weld_mass_kg"] == 3.925


def test_tolerance_stack() -> None:
    result = tolerance_stack(
        segment_tolerances_mm=[3.0, 4.0],
        allowable_total_mm=6.0,
    )
    assert result["worst_case_mm"] == 7.0
    assert result["rss_mm"] == 5.0
    assert result["state"] == "tolerance_probable_fit_trial_erect"


def test_weld_volume_butt_and_unknown() -> None:
    butt = weld_volume(weld_length_m=10.0, leg_size_mm=10.0, weld_type="butt")
    assert butt["weld_mass_kg"] == 6.28
    assert butt["deposition_hours"] == 3.14
    with pytest.raises(ValidationError, match="unknown weld type"):
        weld_volume(weld_length_m=10.0, leg_size_mm=10.0, weld_type="spot")


def test_tolerance_stack_bands() -> None:
    guaranteed = tolerance_stack(segment_tolerances_mm=[2.0, 2.0], allowable_total_mm=6.0)
    assert guaranteed["worst_case_mm"] == 4.0
    assert guaranteed["state"] == "tolerance_guaranteed_fit"
    exceeds = tolerance_stack(segment_tolerances_mm=[5.0, 5.0], allowable_total_mm=6.0)
    assert exceeds["worst_case_mm"] == 10.0
    assert exceeds["rss_mm"] == 7.0711
    assert exceeds["state"] == "tolerance_stack_exceeds_allowance"
    with pytest.raises(ValidationError, match="at least one segment"):
        tolerance_stack(segment_tolerances_mm=[], allowable_total_mm=6.0)
