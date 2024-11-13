"""Duct grouting screening tests."""

from __future__ import annotations

import pytest

from spanmark import grout


def test_duct_volume_net_of_strand() -> None:
    volume = grout.duct_volume_litres(
        duct_diameter_mm=100.0, duct_length_m=50.0, strand_area_mm2=1500.0
    )
    assert volume == pytest.approx(317.7, abs=1.0)


def test_grout_take_states() -> None:
    result = grout.grout_take_assessment(
        duct_diameter_mm=100.0,
        duct_length_m=50.0,
        strand_area_mm2=1500.0,
        grout_pumped_litres=320.0,
    )
    assert result["state"] == "acceptable"
    short = grout.grout_take_assessment(
        duct_diameter_mm=100.0,
        duct_length_m=50.0,
        strand_area_mm2=1500.0,
        grout_pumped_litres=200.0,
    )
    assert short["state"] == "under_grouted"
