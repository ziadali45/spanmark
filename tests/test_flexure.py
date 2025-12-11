"""Flexure screening tests."""

from __future__ import annotations

from spanmark import flexure


def test_moment_capacity_ductile_section() -> None:
    result = flexure.moment_capacity_knm(
        steel_area_mm2=3000.0,
        steel_yield_mpa=500.0,
        effective_depth_mm=900.0,
        width_mm=400.0,
        concrete_strength_mpa=40.0,
    )
    assert result["moment_capacity_knm"] > 1000.0
    assert result["state"] == "acceptable"


def test_over_reinforced_is_brittle() -> None:
    result = flexure.moment_capacity_knm(
        steel_area_mm2=20000.0,
        steel_yield_mpa=500.0,
        effective_depth_mm=900.0,
        width_mm=400.0,
        concrete_strength_mpa=40.0,
    )
    assert result["state"] == "over_reinforced_brittle"


def test_cfrp_strengthening_adequate() -> None:
    result = flexure.cfrp_strengthening(
        steel_area_mm2=3000.0,
        steel_yield_mpa=500.0,
        effective_depth_mm=900.0,
        width_mm=400.0,
        concrete_strength_mpa=40.0,
        laminate_area_mm2=200.0,
        laminate_strength_mpa=2800.0,
        substrate_condition="sound_prepared",
        required_moment_knm=1500.0,
    )
    assert result["bond_efficiency"] == 0.85
    assert result["laminate_moment_knm"] == 406.98
    assert result["strengthened_moment_knm"] == 1674.26
    assert result["state"] == "cfrp_strengthening_adequate"


def test_cfrp_gain_short() -> None:
    result = flexure.cfrp_strengthening(
        steel_area_mm2=3000.0,
        steel_yield_mpa=500.0,
        effective_depth_mm=900.0,
        width_mm=400.0,
        concrete_strength_mpa=40.0,
        laminate_area_mm2=200.0,
        laminate_strength_mpa=2800.0,
        substrate_condition="contaminated",
        required_moment_knm=1500.0,
    )
    assert result["state"] == "cfrp_gain_short_of_required_moment"
