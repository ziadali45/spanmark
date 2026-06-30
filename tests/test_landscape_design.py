"""Tests for landscape design."""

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
