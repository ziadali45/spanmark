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


def test_creep_redistribution_workable() -> None:
    result = composite.creep_redistribution(
        deck_width_mm=3_000.0,
        age_at_loading_days=90.0,
        steel_stress_mpa=200.0,
        steel_capacity_mpa=355.0,
        sustained_share=0.6,
    )
    assert result["creep_coefficient"] == 1.5
    assert result["long_term_modular_ratio"] == 11.4
    assert result["migrated_steel_stress_mpa"] == 256.842
    assert result["state"] == "creep_redistribution_workable"


def test_creep_migration_overstresses_steel() -> None:
    result = composite.creep_redistribution(
        deck_width_mm=3_000.0,
        age_at_loading_days=7.0,
        steel_stress_mpa=300.0,
        steel_capacity_mpa=355.0,
        sustained_share=0.9,
    )
    assert result["creep_coefficient"] == 2.6
    assert result["state"] == "creep_migration_overstresses_steel"
