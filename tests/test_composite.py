"""Composite girder screening."""

from __future__ import annotations

from spanmark import composite


def test_transformed_width_and_shear_flow() -> None:
    assert composite.transformed_width_mm(deck_width_mm=3000.0) == 500.0
    flow = composite.shear_flow_kn_per_m(
        shear_kn=1000.0, first_moment_m3=0.05, second_moment_m4=0.1
    )
    assert flow == 500.0


def test_stud_spacing_assessment() -> None:
    result = composite.stud_assessment(
        shear_flow_kn_per_m_value=500.0,
        stud_capacity_kn=100.0,
        studs_per_section=3,
        spacing_m=0.5,
    )
    assert result["demand_per_section_kn"] == 250.0
    assert result["state"] == "acceptable"
    wide = composite.stud_assessment(
        shear_flow_kn_per_m_value=500.0,
        stud_capacity_kn=100.0,
        studs_per_section=3,
        spacing_m=1.0,
    )
    assert wide["state"] == "studs_overloaded"
