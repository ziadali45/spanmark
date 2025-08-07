"""Whole-life cost: discounting, renewals, comparison."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.whole_life import (
    break_even_discount,
    cost_sensitivity,
    option_comparison,
    whole_life_cost,
)


def test_net_present_cost_exact() -> None:
    result = whole_life_cost(
        upfront_cents=100_000_000,
        annual_maintenance_cents=1_000_000,
        renewal_cents=20_000_000,
        renewal_interval_years=25,
        horizon_years=60,
        discount_rate_pct=3.5,
        residual_share=0.5,
    )
    assert result["maintenance_present_cents"] == 24_944_734
    assert result["renewals"] == 2
    assert result["net_present_cents"] == 136_227_136
    assert result["undiscounted_cents"] == 200_000_000


def test_zero_discount_equals_undiscounted() -> None:
    result = whole_life_cost(
        upfront_cents=10_000,
        annual_maintenance_cents=1_000,
        renewal_cents=5_000,
        renewal_interval_years=10,
        horizon_years=30,
        discount_rate_pct=0.0,
        residual_share=0.0,
    )
    assert result["net_present_cents"] == result["undiscounted_cents"] == 50_000
    assert result["equivalent_annual_cents"] == 1667


def test_sensitivity_names_dominant_input() -> None:
    result = cost_sensitivity(
        upfront_cents=100_000_000,
        annual_maintenance_cents=100_000,
        renewal_cents=1_000_000,
        renewal_interval_years=25,
        horizon_years=60,
        discount_rate_pct=3.5,
        residual_share=0.5,
    )
    assert result["dominant_input"] == "upfront_cents"
    upfront = result["drivers"][0]
    assert upfront["swing_cents"] == 40_000_000
    assert result["drivers"][-1]["swing_cents"] < upfront["swing_cents"]


def test_longer_life_wins_annualised() -> None:
    result = option_comparison(
        first_net_present_cents=120_000_000,
        second_net_present_cents=90_000_000,
        first_life_years=60.0,
        second_life_years=30.0,
    )
    assert result["first_annual_cents"] == 2_000_000
    assert result["state"] == "first_option_wins"


def test_break_even_discount_crossover() -> None:
    # Paying 100000 a year for ten years against 500000 now:
    # the annuity factor must fall to five, near a 15% rate.
    result = break_even_discount(
        first_upfront_cents=0,
        first_annual_cents=100_000,
        second_upfront_cents=500_000,
        second_annual_cents=0,
        horizon_years=10,
    )
    assert result["state"] == "crossover_within_range"
    assert result["difference_at_zero_cents"] == 500_000
    rate = result["break_even_discount_pct"]
    assert rate is not None and 14.0 < float(rate) < 16.0


def test_break_even_discount_one_option_dominates() -> None:
    result = break_even_discount(
        first_upfront_cents=100_000,
        first_annual_cents=10_000,
        second_upfront_cents=500_000,
        second_annual_cents=50_000,
        horizon_years=10,
    )
    assert result["break_even_discount_pct"] is None
    assert result["state"] == "first_always_cheaper"


def test_negative_upfront_rejected() -> None:
    with pytest.raises(ValidationError):
        whole_life_cost(
            upfront_cents=-1,
            annual_maintenance_cents=0,
            renewal_cents=0,
            renewal_interval_years=25,
            horizon_years=60,
            discount_rate_pct=3.5,
            residual_share=0.5,
        )
