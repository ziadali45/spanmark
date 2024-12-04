"""Column screening tests."""

from __future__ import annotations

from spanmark import column


def test_squash_and_slenderness() -> None:
    assert column.circular_radius_of_gyration_m(2.0) == 0.5
    assert column.slenderness_ratio(effective_length_m=15.0, radius_of_gyration_m=0.5) == 30.0
    squash = column.squash_load_kn(
        concrete_area_mm2=3_000_000.0, concrete_strength_mpa=40.0, steel_area_mm2=30_000.0
    )
    assert squash > 100_000.0


def test_column_assessment_states() -> None:
    result = column.column_assessment(
        axial_load_kn=50_000.0,
        concrete_area_mm2=3_000_000.0,
        concrete_strength_mpa=40.0,
        steel_area_mm2=30_000.0,
        effective_length_m=15.0,
        radius_of_gyration_m=0.5,
    )
    assert result["state"] == "acceptable"
    over = column.column_assessment(
        axial_load_kn=500_000.0,
        concrete_area_mm2=3_000_000.0,
        concrete_strength_mpa=40.0,
        steel_area_mm2=30_000.0,
        effective_length_m=15.0,
        radius_of_gyration_m=0.5,
    )
    assert over["state"] == "axial_capacity_exceeded"


def test_interaction_shares_capacity() -> None:
    result = column.interaction_assessment(
        axial_load_kn=40_000.0,
        axial_capacity_kn=100_000.0,
        moment_knm=3_000.0,
        moment_capacity_knm=10_000.0,
    )
    assert result["interaction_utilisation"] == 0.7
    assert result["state"] == "acceptable"
