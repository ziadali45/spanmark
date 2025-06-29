"""Deck ponding screening: shortfall depth and states."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.ponding import ponding_assessment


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
