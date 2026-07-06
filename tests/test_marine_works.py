"""Tests for marine works."""

from spanmark.marine_works import barge_stability, tidal_working_window


def test_tidal_working_window() -> None:
    result = tidal_working_window(
        tidal_range_m=6.0,
        work_level_m=5.0,
        high_water_level_m=8.0,
    )
    assert result["exposed_share"] == 0.5
    assert result["exposed_hours_per_tide"] == 6.21


def test_barge_stability() -> None:
    result = barge_stability(
        barge_length_m=40.0,
        barge_beam_m=12.0,
        load_weight_t=300.0,
        load_height_m=4.0,
    )
    assert result["metacentric_height_m"] > 0.3
