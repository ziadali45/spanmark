"""Deck ponding screening: shortfall depth and states."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.ponding import ponding_assessment, ponding_recovery


def test_shortfall_stands_on_deck() -> None:
    result = ponding_assessment(
        rainfall_mm_h=50.0,
        deck_area_m2=2_000.0,
        scupper_capacity_l_s=20.0,
        storm_hours=2.0,
        runoff_coefficient=0.9,
    )
    assert result["inflow_l_s"] == 25.0
    assert result["shortfall_l_s"] == 5.0
    assert result["ponding_depth_mm"] == 18.0
    assert result["state"] == "ponding_standing"


def test_capacity_clears_storm() -> None:
    result = ponding_assessment(
        rainfall_mm_h=10.0,
        deck_area_m2=2_000.0,
        scupper_capacity_l_s=20.0,
        storm_hours=2.0,
        runoff_coefficient=0.9,
    )
    assert result["ponding_depth_mm"] == 0.0
    assert result["state"] == "acceptable"


def test_deep_ponding_refused_by_state() -> None:
    result = ponding_assessment(
        rainfall_mm_h=100.0,
        deck_area_m2=2_000.0,
        scupper_capacity_l_s=20.0,
        storm_hours=2.0,
        runoff_coefficient=0.9,
    )
    assert result["ponding_depth_mm"] == 108.0
    assert result["state"] == "ponding_deep"


def test_runoff_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        ponding_assessment(
            rainfall_mm_h=50.0,
            deck_area_m2=2_000.0,
            scupper_capacity_l_s=20.0,
            storm_hours=2.0,
            runoff_coefficient=1.2,
        )


def test_recovery_clears_in_half_an_hour() -> None:
    result = ponding_recovery(
        ponding_depth_mm=18.0,
        deck_area_m2=2_000.0,
        scupper_capacity_l_s=20.0,
        blocked_share=0.0,
        continuing_rainfall_mm_h=0.0,
        runoff_coefficient=0.9,
    )
    assert result["stored_litres"] == 36_000.0
    assert result["net_outflow_l_s"] == 20.0
    assert result["recovery_hours"] == 0.5
    assert result["state"] == "ponding_recovers"


def test_recovery_slow_over_a_wide_deck() -> None:
    result = ponding_recovery(
        ponding_depth_mm=60.0,
        deck_area_m2=4_000.0,
        scupper_capacity_l_s=10.0,
        blocked_share=0.0,
        continuing_rainfall_mm_h=0.0,
        runoff_coefficient=0.9,
    )
    assert result["recovery_hours"] == 6.6667
    assert result["state"] == "ponding_recovery_slow"


def test_recovery_refuses_a_time_when_rain_matches_drainage() -> None:
    result = ponding_recovery(
        ponding_depth_mm=100.0,
        deck_area_m2=2_000.0,
        scupper_capacity_l_s=10.0,
        blocked_share=0.5,
        continuing_rainfall_mm_h=10.0,
        runoff_coefficient=0.9,
    )
    assert result["effective_capacity_l_s"] == 5.0
    assert result["net_outflow_l_s"] == 0.0
    assert result["recovery_hours"] is None
    assert result["state"] == "ponding_not_draining"


def test_recovery_blocked_share_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        ponding_recovery(
            ponding_depth_mm=18.0,
            deck_area_m2=2_000.0,
            scupper_capacity_l_s=20.0,
            blocked_share=1.1,
            continuing_rainfall_mm_h=0.0,
            runoff_coefficient=0.9,
        )
