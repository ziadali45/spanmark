from __future__ import annotations

from spanmark import demo, outlook
from spanmark.store import Store
from tests.conftest import ACTOR


def test_demo_budget_outlook(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = outlook.budget_outlook(store, fiscal_year=2026)
    assert result["allocated_cents"] == 50_000_000
    assert result["remaining_cents"] == 50_000_000
    assert result["backlog_cents"] == 850_000
    assert result["backlog_covered"] is True


def test_funding_gap_clears_at_available_share() -> None:
    result = outlook.funding_gap_projection(
        backlog_cents=1000,
        annual_budget_cents=400,
        committed_share=0.5,
        backlog_growth_pct=0.0,
        horizon_years=10,
    )
    assert result["annual_available_cents"] == 200
    assert result["cleared_in_years"] == 5
    assert result["backlog_after_horizon_cents"] == 0
    assert result["gap_widening"] is False


def test_funding_gap_widens_when_growth_outruns_budget() -> None:
    result = outlook.funding_gap_projection(
        backlog_cents=1000,
        annual_budget_cents=200,
        committed_share=0.5,
        backlog_growth_pct=20.0,
        horizon_years=5,
    )
    assert result["cleared_in_years"] is None
    assert result["gap_widening"] is True
    assert result["backlog_after_horizon_cents"] > 1000


def test_required_budget_flat_backlog() -> None:
    # 100000 over five flat years needs 20000 available; half
    # committed grosses that to a 40000 budget, a third uplift.
    result = outlook.required_budget(
        backlog_cents=100_000,
        backlog_growth_pct=0.0,
        committed_share=0.5,
        target_years=5,
        current_budget_cents=30_000,
    )
    assert result["required_available_cents"] == 20_000
    assert result["required_budget_cents"] == 40_000
    assert result["uplift_share"] == 0.3333
    assert result["state"] == "major_uplift_needed_for_target"


def test_required_budget_growing_backlog() -> None:
    # Grown backlog 121000 over payment weight 1 + 1.1 = 2.1
    # needs 57619 available with nothing committed.
    result = outlook.required_budget(
        backlog_cents=100_000,
        backlog_growth_pct=10.0,
        committed_share=0.0,
        target_years=2,
        current_budget_cents=60_000,
    )
    assert result["required_available_cents"] == 57_619
    assert result["required_budget_cents"] == 57_619
    assert result["state"] == "current_budget_clears_in_target"


def test_investment_outlook_combines_programmes(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = outlook.investment_outlook(store, fiscal_year=2026)
    assert result["routine_inspection_cents"] == 740_000
    assert result["renewal_candidates"] == 0
    empty = outlook.budget_outlook(store, fiscal_year=2030)
    assert empty["allocated_cents"] == 0
    assert empty["backlog_covered"] is False


def test_funding_ramp_clears_in_year_three() -> None:
    # Available sums 400000, 500000, 625000 against a flat
    # million backlog: 600000, then 100000, then cleared.
    result = outlook.funding_ramp(
        backlog_cents=1_000_000,
        starting_budget_cents=400_000,
        budget_ramp_pct=25.0,
        committed_share=0.0,
        backlog_growth_pct=0.0,
        horizon_years=10,
    )
    assert result == {
        "cleared_in_years": 3,
        "cumulative_available_cents": 1_525_000,
        "peak_backlog_cents": 1_000_000,
        "backlog_after_horizon_cents": 0,
        "state": "ramp_clears_backlog",
    }


def test_funding_ramp_never_catches_growing_backlog() -> None:
    result = outlook.funding_ramp(
        backlog_cents=1_000_000,
        starting_budget_cents=10_000,
        budget_ramp_pct=1.0,
        committed_share=0.5,
        backlog_growth_pct=10.0,
        horizon_years=5,
    )
    assert result["cleared_in_years"] is None
    assert result["state"] == "ramp_never_catches_backlog"
    assert result["backlog_after_horizon_cents"] > 1_000_000


def test_commitment_profile_free_budget() -> None:
    # Half of next year's 100M budget is committed, leaving
    # 50M free against a 25M backlog: coverage exactly two.
    result = outlook.commitment_profile(
        annual_budget_cents=100_000_000,
        committed_next_year_cents=50_000_000,
        committed_year_after_cents=25_000_000,
        committed_later_cents=25_000_000,
        backlog_cents=25_000_000,
    )
    assert result["total_committed_cents"] == 100_000_000
    assert result["committed_years_of_budget"] == 1.0
    assert result["backlog_coverage_share"] == 2.0
    assert result["state"] == "commitments_leave_real_choice"


def test_funding_stability_flat_cash() -> None:
    result = outlook.funding_stability(
        annual_budget_cents=100_000_000,
        budget_variation_share=0.05,
        years_of_flat_budget=4,
        inflation_pct_per_year=4.0,
        backlog_growth_share_per_year=0.03,
    )
    assert result["real_change_share_per_year"] == -0.04
    assert result["state"] == "flat_cash_falling_real_growing_backlog"


def test_outlook_scenario_spread_narrow() -> None:
    result = outlook.outlook_scenario_spread(
        optimistic_backlog_cents=90_000_000,
        central_backlog_cents=100_000_000,
        pessimistic_backlog_cents=110_000_000,
        annual_budget_cents=100_000_000,
        scenarios_with_probabilities=3,
    )
    assert result["spread_budget_years"] == 0.2
    assert result["state"] == "scenarios_one_future_three_hats"


def test_funding_cliff() -> None:
    result = outlook.funding_cliff(
        funding_before_cents=100_000_000,
        funding_after_cents=60_000_000,
        commitments_cents=75_000_000,
    )
    assert result["drop_share"] == 0.4
    assert result["shortfall_cents"] == 15_000_000
    assert result["state"] == "funding_below_commitments"


def test_backlog_burn_rate() -> None:
    result = outlook.backlog_burn_rate(
        backlog_cents=500_000_000,
        annual_spend_cents=40_000_000,
        annual_growth_share=0.1,
    )
    assert result["net_burn_cents"] == -10_000_000
    assert result["state"] == "backlog_growing_despite_spend"


def test_funding_volatility() -> None:
    result = outlook.funding_volatility(
        mean_annual_cents=100_000_000,
        standard_deviation_cents=40_000_000,
        years_observed=10,
    )
    assert result["coefficient_of_variation"] == 0.4
    assert result["state"] == "funding_highly_volatile"


def test_commitment_coverage() -> None:
    result = outlook.commitment_coverage(
        committed_cents=115_000_000,
        budget_cents=100_000_000,
        contingency_share=0.1,
    )
    assert result["coverage_share"] == 1.15
    assert result["state"] == "commitments_exceed_budget_and_contingency"


def test_scenario_funding_range() -> None:
    result = outlook.scenario_funding_range(
        pessimistic_cents=60_000_000,
        central_cents=80_000_000,
        optimistic_cents=95_000_000,
        need_cents=100_000_000,
    )
    assert result["spread_cents"] == 35_000_000
    assert result["state"] == "unfunded_in_all_scenarios"


def test_inflation_erosion() -> None:
    result = outlook.inflation_erosion(
        budget_cents=100_000_000,
        inflation_share_per_year=0.05,
        years=5,
        uplift_share_per_year=0.0,
    )
    assert result["real_cents"] == 78_352_617
    assert result["state"] == "real_budget_eroded_fifth"
