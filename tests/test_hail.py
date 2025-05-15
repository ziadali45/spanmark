from __future__ import annotations

import pytest

from spanmark import hail


def test_terminal_velocity_and_stone_energy() -> None:
    assert hail.terminal_velocity_m_s(stone_diameter_mm=25.0) == pytest.approx(22.14)
    assert hail.stone_energy_j(stone_diameter_mm=25.0) == pytest.approx(1.839)
    assert hail.stone_energy_j(stone_diameter_mm=50.0) == pytest.approx(29.399)


def test_hail_assessment_states() -> None:
    severe = hail.hail_assessment(
        stone_diameter_mm=25.0,
        stones_per_m2=50.0,
        deck_area_m2=2_000.0,
        storm_duration_min=10.0,
    )
    assert severe["state"] == "severe_hail"
    assert severe["total_stones"] == 100_000
    puncturing = hail.hail_assessment(
        stone_diameter_mm=50.0,
        stones_per_m2=20.0,
        deck_area_m2=2_000.0,
        storm_duration_min=10.0,
    )
    assert puncturing["state"] == "membrane_puncture_expected"
    assert puncturing["stones_per_minute"] == 4_000
    light = hail.hail_assessment(
        stone_diameter_mm=5.0,
        stones_per_m2=10.0,
        deck_area_m2=2_000.0,
        storm_duration_min=10.0,
    )
    assert light["state"] == "hail_light"
