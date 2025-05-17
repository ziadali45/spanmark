from __future__ import annotations

import pytest

from spanmark import ashfall


def test_wet_ash_weighs_double_dry() -> None:
    assert ashfall.ash_load_kpa(depth_mm=50.0, wet_share=0.0) == pytest.approx(0.3924)
    assert ashfall.ash_load_kpa(depth_mm=50.0, wet_share=1.0) == pytest.approx(0.7848)
    assert ashfall.ash_load_kpa(depth_mm=50.0, wet_share=0.5) == pytest.approx(0.5886)


def test_removal_volume_bulks_up() -> None:
    assert ashfall.removal_volume_m3(depth_mm=50.0, deck_area_m2=2_000.0) == pytest.approx(130.0)


def test_ashfall_assessment_states() -> None:
    restricted = ashfall.ashfall_assessment(
        depth_mm=50.0, wet_share=1.0, spare_capacity_kpa=1.0, deck_area_m2=2_000.0
    )
    assert restricted["state"] == "restrict_to_light_traffic"
    assert restricted["spare_capacity_share"] == pytest.approx(0.7848)
    greasy = ashfall.ashfall_assessment(
        depth_mm=20.0, wet_share=1.0, spare_capacity_kpa=5.0, deck_area_m2=2_000.0
    )
    assert greasy["state"] == "grip_lost_wet_ash"
    dry = ashfall.ashfall_assessment(
        depth_mm=20.0, wet_share=0.0, spare_capacity_kpa=5.0, deck_area_m2=2_000.0
    )
    assert dry["state"] == "removal_due"
    light = ashfall.ashfall_assessment(
        depth_mm=5.0, wet_share=0.0, spare_capacity_kpa=5.0, deck_area_m2=2_000.0
    )
    assert light["state"] == "ash_light"
    assert light["removal_volume_m3"] == pytest.approx(13.0)
