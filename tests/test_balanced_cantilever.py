"""Tests for balanced cantilever construction."""

from spanmark.balanced_cantilever import closure_pour, unbalanced_moment


def test_unbalanced_moment() -> None:
    result = unbalanced_moment(segment_weight_t=100.0, cantilever_length_m=50.0)
    assert result["unbalanced_moment_t_m"] == 9000.0
    assert result["state"] == "unbalanced_moment_material"


def test_closure_pour() -> None:
    result = closure_pour(
        closure_length_m=2.0,
        cross_section_area_m2=8.0,
        temperature_swing_c=20.0,
    )
    assert result["closure_volume_m3"] == 16.0
    assert result["state"] == "closure_temperature_swing_high_lock_tips"


def test_unbalanced_moment_bands() -> None:
    large = unbalanced_moment(segment_weight_t=200.0, cantilever_length_m=50.0)
    assert large["unbalanced_moment_t_m"] == 14_000.0
    assert large["state"] == "unbalanced_moment_large_temporary_fixity_needed"
    modest = unbalanced_moment(segment_weight_t=50.0, cantilever_length_m=20.0)
    assert modest["unbalanced_moment_t_m"] == 2600.0
    assert modest["state"] == "unbalanced_moment_modest"


def test_closure_pour_bands() -> None:
    night = closure_pour(closure_length_m=2.0, cross_section_area_m2=8.0, temperature_swing_c=12.0)
    assert night["closure_volume_m3"] == 16.0
    assert night["state"] == "closure_pour_at_night"
    favourable = closure_pour(
        closure_length_m=2.0, cross_section_area_m2=8.0, temperature_swing_c=5.0
    )
    assert favourable["state"] == "closure_conditions_favourable"
