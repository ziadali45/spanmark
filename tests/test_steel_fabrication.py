"""Tests for steel fabrication."""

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
