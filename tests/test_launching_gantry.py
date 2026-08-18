"""Tests for launching gantries."""

import pytest

from spanmark.errors import ValidationError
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


def test_gantry_reaction_bands() -> None:
    heavy = gantry_reaction(gantry_weight_t=900.0, segment_weight_t=100.0)
    assert heavy["reaction_per_support_t"] == 500.0
    assert heavy["state"] == "gantry_reaction_heavy_check_deck"
    moderate = gantry_reaction(gantry_weight_t=300.0, segment_weight_t=100.0)
    assert moderate["reaction_per_support_t"] == 200.0
    assert moderate["reaction_kn"] == 1962.0
    assert moderate["state"] == "gantry_reaction_moderate"


def test_wind_operating_limit_bands() -> None:
    caution = wind_operating_limit(
        wind_speed_m_s=12.0, segment_sail_area_m2=30.0, crane_capacity_share_used=0.5
    )
    assert caution["wind_force_kn"] == 2.646
    assert caution["state"] == "lifting_caution_monitor_gusts"
    permitted = wind_operating_limit(
        wind_speed_m_s=8.0, segment_sail_area_m2=30.0, crane_capacity_share_used=0.5
    )
    assert permitted["wind_force_kn"] == 1.176
    assert permitted["state"] == "lifting_permitted"
    with pytest.raises(ValidationError, match=r"capacity share must be in"):
        wind_operating_limit(
            wind_speed_m_s=8.0, segment_sail_area_m2=30.0, crane_capacity_share_used=1.5
        )
