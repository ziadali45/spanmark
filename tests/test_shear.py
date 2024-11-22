"""Shear screening tests."""

from __future__ import annotations

from spanmark import shear


def test_link_capacity_scales_with_spacing() -> None:
    close = shear.link_shear_capacity_kn(
        link_area_mm2=157.0, link_spacing_mm=150.0, effective_depth_mm=900.0
    )
    wide = shear.link_shear_capacity_kn(
        link_area_mm2=157.0, link_spacing_mm=300.0, effective_depth_mm=900.0
    )
    assert close > wide > 0


def test_shear_assessment_states() -> None:
    result = shear.shear_assessment(
        shear_kn=400.0,
        width_mm=400.0,
        effective_depth_mm=900.0,
        concrete_strength_mpa=40.0,
        link_area_mm2=157.0,
        link_spacing_mm=150.0,
    )
    assert result["total_capacity_kn"] > 400.0
    assert result["state"] in ("acceptable", "shear_margin_low")
    over = shear.shear_assessment(
        shear_kn=5000.0,
        width_mm=400.0,
        effective_depth_mm=900.0,
        concrete_strength_mpa=40.0,
        link_area_mm2=157.0,
        link_spacing_mm=150.0,
    )
    assert over["state"] == "shear_capacity_exceeded"


def test_torsion_cracking() -> None:
    result = shear.torsion_assessment(
        torque_knm=10.0,
        section_width_mm=400.0,
        section_depth_mm=900.0,
        concrete_strength_mpa=40.0,
    )
    assert result["cracking_torque_knm"] > 10.0
    assert result["state"] == "acceptable"
