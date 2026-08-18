"""Tests for landscape design."""

import pytest

from spanmark.errors import ValidationError
from spanmark.landscape_design import planting_survival, screening_growth


def test_planting_survival() -> None:
    result = planting_survival(trees_planted=100, survival_share=0.8)
    assert result["expected_survivors"] == 80.0
    assert result["final_tree_count"] == 96.0


def test_screening_growth() -> None:
    result = screening_growth(
        initial_height_m=1.0,
        growth_rate_m_per_year=0.5,
        target_height_m=6.0,
    )
    assert result["years_to_target"] == 10.0
    assert result["state"] == "screening_medium_term"


def test_planting_survival_bands() -> None:
    poor = planting_survival(trees_planted=100, survival_share=0.6)
    assert poor["expected_survivors"] == 60.0
    assert poor["final_tree_count"] == 84.0
    assert poor["state"] == "survival_poor_improve_stock_and_aftercare"
    moderate = planting_survival(trees_planted=100, survival_share=0.8)
    assert moderate["state"] == "survival_moderate"
    good = planting_survival(trees_planted=100, survival_share=0.9)
    assert good["final_tree_count"] == 99.0
    assert good["state"] == "survival_good"
    with pytest.raises(ValidationError, match=r"survival share must be in"):
        planting_survival(trees_planted=100, survival_share=1.5)


def test_screening_growth_bands() -> None:
    slow = screening_growth(initial_height_m=1.0, growth_rate_m_per_year=0.2, target_height_m=6.0)
    assert slow["years_to_target"] == 25.0
    assert slow["state"] == "screening_slow_plant_larger_stock"
    soon = screening_growth(initial_height_m=1.0, growth_rate_m_per_year=1.0, target_height_m=3.0)
    assert soon["years_to_target"] == 2.0
    assert soon["state"] == "screening_effective_soon"
