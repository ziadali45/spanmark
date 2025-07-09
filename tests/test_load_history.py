"""Load history: Miner damage, equivalent range, growth."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.load_history import (
    growth_adjusted_life,
    spectrum_damage,
    spectrum_equivalent_range,
)


def test_miner_damage_exhausted() -> None:
    result = spectrum_damage(
        stress_range_mpa=60.0,
        cycles_per_year=200_000.0,
        detail_category_mpa=71.0,
        years_elapsed=30.0,
    )
    assert result["allowable_cycles"] == 3_313_991
    assert result["consumed_share"] == 1.8105
    assert result["state"] == "fatigue_life_exhausted"


def test_equivalent_range_weighted_to_heavy() -> None:
    result = spectrum_equivalent_range(
        heavy_share=0.05,
        heavy_range_mpa=90.0,
        light_range_mpa=30.0,
        total_cycles_per_year=1_000_000.0,
        detail_category_mpa=71.0,
    )
    assert result["equivalent_range_mpa"] == 39.6
    assert result["heavy_damage_share"] == 0.587
    assert result["life_years"] == 11.5


def test_growth_erodes_remaining_life() -> None:
    result = growth_adjusted_life(remaining_years=30.0, traffic_growth_pct=2.0)
    assert result["adjusted_years"] == 23.7
    assert result["years_lost"] == 6.3
    assert result["state"] == "growth_shortens_life"


def test_share_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        spectrum_equivalent_range(
            heavy_share=1.2,
            heavy_range_mpa=90.0,
            light_range_mpa=30.0,
            total_cycles_per_year=1_000_000.0,
            detail_category_mpa=71.0,
        )
