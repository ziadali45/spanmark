"""Tests for launching gantries."""

from spanmark.launching_gantry import gantry_reaction, wind_operating_limit


def test_gantry_reaction() -> None:
    result = gantry_reaction(gantry_weight_t=500.0, segment_weight_t=100.0)
    assert result["reaction_per_support_t"] == 300.0
    assert result["state"] == "gantry_reaction_material"


def test_wind_operating_limit() -> None:
    result = wind_operating_limit(
        wind_speed_m_s=16.0,
        segment_sail_area_m2=30.0,
        crane_capacity_share_used=0.5,
    )
    assert result["state"] == "lifting_suspended"
