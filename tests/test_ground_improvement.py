"""Tests for ground improvement."""

import pytest

from spanmark.errors import ValidationError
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


def test_stone_column_layout_bands() -> None:
    high = stone_column_layout(treatment_area_m2=1000.0, spacing_m=1.2)
    assert high["column_count"] == 695
    assert high["area_replacement_ratio"] == 0.3491
    assert high["state"] == "replacement_ratio_high"
    low = stone_column_layout(treatment_area_m2=1000.0, spacing_m=3.0)
    assert low["column_count"] == 112
    assert low["area_replacement_ratio"] == 0.0559
    assert low["state"] == "replacement_ratio_low_tighten_spacing"


def test_surcharge_consolidation_bands() -> None:
    material = surcharge_consolidation(
        clay_thickness_m=4.0, consolidation_coefficient_m2_per_year=2.0
    )
    assert material["consolidation_years"] == 1.696
    assert material["state"] == "consolidation_programme_material"
    quick = surcharge_consolidation(clay_thickness_m=2.0, consolidation_coefficient_m2_per_year=2.0)
    assert quick["consolidation_years"] == 0.424
    assert quick["consolidation_months"] == 5.088
    assert quick["state"] == "consolidation_quick"
    half = surcharge_consolidation(
        clay_thickness_m=10.0,
        consolidation_coefficient_m2_per_year=2.0,
        target_consolidation_share=0.5,
    )
    assert half["consolidation_years"] == 2.4625
    with pytest.raises(ValidationError, match=r"target share must be in"):
        surcharge_consolidation(
            clay_thickness_m=10.0,
            consolidation_coefficient_m2_per_year=2.0,
            target_consolidation_share=1.0,
        )
