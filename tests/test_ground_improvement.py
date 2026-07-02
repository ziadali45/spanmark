"""Tests for ground improvement."""

from spanmark.ground_improvement import stone_column_layout, surcharge_consolidation


def test_stone_column_layout() -> None:
    result = stone_column_layout(treatment_area_m2=1000.0)
    assert result["column_count"] == 251
    assert result["state"] == "replacement_ratio_typical"


def test_surcharge_consolidation() -> None:
    result = surcharge_consolidation(
        clay_thickness_m=10.0,
        consolidation_coefficient_m2_per_year=2.0,
    )
    assert result["consolidation_years"] == 10.6
    assert result["state"] == "consolidation_slow_vertical_drains_needed"
