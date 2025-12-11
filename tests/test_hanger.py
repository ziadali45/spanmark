"""Hanger replacement load transfer screening."""

from __future__ import annotations

import pytest

from spanmark import hanger
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "hanger_load_kn": 1_200.0,
    "temporary_share": 0.75,
    "neighbour_count": 2,
    "neighbour_load_kn": 1_100.0,
    "neighbour_capacity_kn": 1_600.0,
    "temporary_capacity_kn": 1_000.0,
    "deck_lift_mm": 8.0,
    "lift_limit_mm": 15.0,
}


_assess = assess_with(_BASE, hanger.hanger_assessment)


def test_transferred_load() -> None:
    transferred = hanger.transferred_load_kn(
        hanger_load_kn=1_200.0, temporary_share=0.75, neighbour_count=2
    )
    assert transferred == 150.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["neighbour_total_kn"] == 1_250.0
    assert answer["state"] == "acceptable"
    assert _assess(neighbour_capacity_kn=1_200.0)["state"] == "neighbour_capacity_exceeded"
    assert _assess(temporary_capacity_kn=800.0)["state"] == "temporary_capacity_exceeded"
    assert _assess(deck_lift_mm=25.0)["state"] == "deck_lift_excessive"
    assert _assess(neighbour_capacity_kn=1_350.0)["state"] == "neighbour_share_high"


def test_hanger_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(neighbour_count=0)


def test_socket_life_adequate() -> None:
    result = hanger.socket_corrosion_life(
        protection_system="sealed",
        socket_wall_mm=20.0,
        minimum_wall_mm=12.0,
        age_years=20.0,
        water_ingress_share=0.25,
        design_life_years=100.0,
    )
    assert result["effective_corrosion_mm_per_year"] == 0.005
    assert result["wall_lost_mm"] == 0.1
    assert result["remaining_wall_mm"] == 19.9
    assert result["state"] == "socket_life_adequate"


def test_socket_life_short() -> None:
    result = hanger.socket_corrosion_life(
        protection_system="unprotected",
        socket_wall_mm=20.0,
        minimum_wall_mm=12.0,
        age_years=30.0,
        water_ingress_share=0.75,
        design_life_years=100.0,
    )
    assert result["effective_corrosion_mm_per_year"] == 0.12
    assert result["remaining_wall_mm"] == 16.4
    assert result["state"] == "socket_life_short_of_design_life"
