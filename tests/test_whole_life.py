"""Whole-life cost: discounting, renewals, comparison."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.whole_life import (
    break_even_discount,
    carbon_priced_life,
    cost_sensitivity,
    optimism_bias_check,
    option_comparison,
    option_value_waiting,
    residual_value_credit,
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


def test_carbon_priced_life_undiscounted() -> None:
    # Cash: 1000000 + 10 * 50000 = 1500000. Carbon at 10000
    # cents a tonne: 40 embodied plus 2 a year for ten years
    # is 60 tonnes, 600000 cents, share 600/2100 = 0.2857.
    result = carbon_priced_life(
        upfront_cents=1_000_000,
        annual_maintenance_cents=50_000,
        horizon_years=10,
        discount_rate_pct=0.0,
        embodied_tonnes=40.0,
        annual_tonnes=2.0,
        carbon_price_cents_per_tonne=10_000,
    )
    assert result["cash_present_cents"] == 1_500_000
    assert result["carbon_present_cents"] == 600_000
    assert result["total_present_cents"] == 2_100_000
    assert result["carbon_share"] == 0.2857
    assert result["lifetime_tonnes"] == 60.0
    assert result["state"] == "carbon_dominates_the_decision"


def test_residual_value_credit_undiscounted() -> None:
    # Half the life remains at the horizon and condition is
    # perfect, undiscounted: credit is half the 100M cost.
    result = residual_value_credit(
        intervention_cost_cents=100_000_000,
        design_life_years=80.0,
        horizon_years=40.0,
        discount_rate_pct=0.0,
        condition_share_at_horizon=1.0,
    )
    assert result["remaining_life_share"] == 0.5
    assert result["residual_credit_cents"] == 50_000_000
    assert result["net_cost_after_credit_cents"] == 50_000_000
    assert result["state"] == "ranking_dominated_by_horizon_choice"


def test_option_value_waiting_worth_decay() -> None:
    result = option_value_waiting(
        decision_cost_cents=100_000_000,
        uncertainty_share=0.4,
        years_until_information=1.0,
        deterioration_cost_per_year_cents=5_000_000,
        discount_pct=0.0,
    )
    assert result["information_value_cents"] == 40_000_000
    assert result["net_waiting_value_cents"] == 35_000_000
    assert result["state"] == "wait_for_information_worth_decay"


def test_optimism_bias_check_unpriced() -> None:
    result = optimism_bias_check(
        forecast_cost_cents=100_000_000,
        reference_class_overrun_share=0.4,
        contingency_included_share=0.1,
        forecast_benefit_share_of_cost=1.5,
        reference_class_benefit_shortfall_share=0.2,
    )
    assert result["uplift_still_needed_share"] == 0.3
    assert result["state"] == "contingency_below_reference_class_history"


def test_maintenance_deferral_cost() -> None:
    from spanmark.whole_life import maintenance_deferral_cost

    result = maintenance_deferral_cost(
        repair_now_cents=10_000_000,
        deterioration_share_per_year=0.1,
        defer_years=5,
        discount_rate_pct=0.0,
    )
    assert result["future_cost_cents"] == 16_105_100
    assert result["state"] == "deferral_costly"


def test_renewal_timing_value() -> None:
    from spanmark.whole_life import renewal_timing_value

    result = renewal_timing_value(
        renewal_cents=50_000_000,
        annual_maintenance_cents=10_000_000,
        remaining_life_years=10,
        discount_rate_pct=0.0,
    )
    assert result["maintain_present_cents"] == 100_000_000
    assert result["state"] == "renewal_cheaper_than_maintaining"


def test_annualised_present_cost() -> None:
    from spanmark.whole_life import annualised_present_cost

    result = annualised_present_cost(
        present_cost_cents=100_000_000,
        life_years=50,
        discount_rate_pct=0.0,
    )
    assert result["equivalent_annual_cents"] == 2_000_000
    assert result["state"] == "annual_charge_computed"


def test_sunk_cost_check() -> None:
    from spanmark.whole_life import sunk_cost_check

    result = sunk_cost_check(
        sunk_cents=90_000_000,
        remaining_cost_cents=20_000_000,
        benefit_cents=15_000_000,
    )
    assert result["benefit_cost_ratio"] == 0.75
    assert result["state"] == "remaining_cost_exceeds_benefit"


def test_carbon_payback_period() -> None:
    from spanmark.whole_life import carbon_payback_period

    result = carbon_payback_period(
        embodied_carbon_t=500.0,
        annual_saving_t=20.0,
        life_years=20,
    )
    assert result["payback_years"] == 25.0
    assert result["state"] == "carbon_payback_beyond_life"


def test_disruption_cost_comparison() -> None:
    from spanmark.whole_life import disruption_cost_comparison

    result = disruption_cost_comparison(
        closure_days=30,
        daily_user_cost_cents=2_000_000,
        night_work_premium_cents=10_000_000,
        night_closure_days=30,
    )
    assert result["day_closure_cost_cents"] == 60_000_000
    assert result["night_working_cost_cents"] == 25_000_000
    assert result["state"] == "night_working_cheaper_overall"
