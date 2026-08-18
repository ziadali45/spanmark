"""Tests for stainless reinforcement economics."""

from spanmark.stainless_reinforcement import chloride_threshold_grade, whole_life_comparison


def test_whole_life_comparison() -> None:
    result = whole_life_comparison(
        carbon_steel_cost=100.0,
        stainless_cost=400.0,
        carbon_repair_cost=500.0,
        repairs_avoided=2,
        discount_rate=0.0,
    )
    assert result["premium"] == 300.0
    assert result["net_benefit"] == 700.0
    assert result["state"] == "stainless_premium_justified"


def test_chloride_threshold_grade() -> None:
    result = chloride_threshold_grade(exposure="tidal", cover_mm=50.0)
    assert result["recommended_grade"] == "1.4462"
