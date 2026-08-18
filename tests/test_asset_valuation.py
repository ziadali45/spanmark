"""Tests for depreciated replacement cost."""

from spanmark.asset_valuation import depreciated_value


def test_depreciated_value() -> None:
    result = depreciated_value(
        replacement_cost=10_000_000.0,
        health_index=80.0,
        age_years=30.0,
        design_life_years=100.0,
    )
    assert result["depreciated_value"] == 7_000_000.0
    assert result["renewal_liability"] == 3_000_000.0
