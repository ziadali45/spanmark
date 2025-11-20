"""Deck slab punching shear screening."""

from __future__ import annotations

import pytest

from spanmark import slab


def test_punching_capacity() -> None:
    capacity = slab.punching_capacity_kn(
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    # Stress 0.33*6=1.98 MPa around 2280 mm perimeter, 170 deep.
    assert capacity == pytest.approx(767.0, abs=5.0)


def test_wheel_load_states() -> None:
    heavy = slab.wheel_load_assessment(
        wheel_load_kn=800.0,
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    assert heavy["state"] == "punching_risk"
    light = slab.wheel_load_assessment(
        wheel_load_kn=100.0,
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    assert light["state"] == "acceptable"


def test_two_way_slab_moment_workable() -> None:
    result = slab.two_way_slab_moment(
        short_span_m=4.0,
        long_span_m=4.0,
        uniform_load_kpa=10.0,
        moment_capacity_knm_m=20.0,
        support_share=1.0,
    )
    assert result["aspect_ratio"] == 1.0
    assert result["moment_coefficient"] == 0.05
    assert result["design_moment_knm_m"] == 8.0
    assert result["utilisation"] == 0.4
    assert result["state"] == "two_way_slab_moment_workable"


def test_two_way_panel_behaves_one_way() -> None:
    result = slab.two_way_slab_moment(
        short_span_m=4.0,
        long_span_m=8.0,
        uniform_load_kpa=10.0,
        moment_capacity_knm_m=15.0,
        support_share=1.0,
    )
    assert result["design_moment_knm_m"] == 12.8
    assert result["state"] == "panel_behaves_one_way_check_strip"
