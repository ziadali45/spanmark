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


def test_tidal_window_bands() -> None:
    generous = tidal_working_window(tidal_range_m=6.0, work_level_m=9.0, high_water_level_m=8.0)
    assert generous["exposed_share"] == 1.0
    assert generous["exposed_hours_per_tide"] == 12.42
    assert generous["state"] == "tidal_window_generous"
    workable = tidal_working_window(tidal_range_m=6.0, work_level_m=5.0, high_water_level_m=8.0)
    assert workable["state"] == "tidal_window_workable"
    restrictive = tidal_working_window(tidal_range_m=6.0, work_level_m=1.0, high_water_level_m=8.0)
    assert restrictive["exposed_share"] == 0.0
    assert restrictive["exposed_hours_per_tide"] == 0.0
    assert restrictive["state"] == "tidal_window_restrictive_cofferdam"


def test_barge_stability_bands() -> None:
    marginal = barge_stability(
        barge_length_m=40.0, barge_beam_m=6.0, load_weight_t=300.0, load_height_m=8.0
    )
    assert marginal["metacentric_height_m"] < 0.3
    assert marginal["state"] == "barge_stability_marginal_ballast"
    adequate = barge_stability(
        barge_length_m=40.0, barge_beam_m=6.0, load_weight_t=200.0, load_height_m=2.5
    )
    assert 0.3 < adequate["metacentric_height_m"] < 1.0
    assert adequate["state"] == "barge_stability_adequate"
    stiff = barge_stability(
        barge_length_m=40.0, barge_beam_m=12.0, load_weight_t=300.0, load_height_m=4.0
    )
    assert stiff["metacentric_height_m"] > 1.0
    assert stiff["state"] == "barge_stability_stiff"
