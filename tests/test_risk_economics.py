from __future__ import annotations

from spanmark import economics, risk
from spanmark.store import Store
from tests.conftest import make_bridge, make_element, make_span


def test_replacement_value_from_spans(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    value = economics.replacement_value(store, bridge["id"])
    # One 60 m beam span, 11 m wide, at 450000 cents/m2.
    assert value["basis"] == "spans"
    assert value["replacement_cents"] == 60 * 11 * 450_000
    assert value["deck_area_m2"] == 1320.0
    # Health 97.0 from the standard element fixture.
    assert value["depreciated_cents"] == round(60 * 11 * 450_000 * 0.97)
    assert value["annual_maintenance_cents"] == round(60 * 11 * 450_000 * 0.008)


def test_replacement_value_without_spans_uses_default(store: Store) -> None:
    bridge = make_bridge(store)
    value = economics.replacement_value(store, bridge["id"])
    assert value["basis"] == "bridge_length_default_rate"
    assert value["replacement_cents"] == 120 * 11 * 500_000


def test_network_value_sums_bridges(store: Store) -> None:
    make_bridge(store, code="BR-001")
    make_bridge(store, code="BR-002")
    network = economics.network_value(store)
    assert network["bridges"] == 2
    assert network["replacement_cents"] == 2 * 120 * 11 * 500_000


def test_lifecycle_cost_discounting(store: Store) -> None:
    bridge = make_bridge(store)
    result = economics.lifecycle_cost(store, bridge["id"], years=10, discount_pct=0.0)
    assert result["present_value_cents"] == result["undiscounted_cents"]
    discounted = economics.lifecycle_cost(store, bridge["id"], years=10, discount_pct=5.0)
    assert discounted["present_value_cents"] < discounted["undiscounted_cents"]


def test_bridge_risk_components(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    result = risk.bridge_risk(store, bridge["id"], as_of="2026-01-01")
    # Health 97 -> 3 points; no rating -> 20; age 41 -> 0; no traffic.
    assert result["health_points"] == 3.0
    assert result["rating_points"] == 20.0
    assert result["age_points"] == 0.0
    assert result["risk_score"] == 23.0
    assert result["band"] == "low"
    bands = risk.risk_bands(store, as_of="2026-01-01")
    assert bands == {
        "as_of": "2026-01-01",
        "bridges": 1,
        "high": 0,
        "medium": 0,
        "low": 1,
        "state": "no_high_band_bridges",
    }


def test_exposure_concentration_spread() -> None:
    # Weighted: 100 + 150 + 90 = 340; high share 100/340;
    # Herfindahl .01 + .09 + .36 = .46.
    result = risk.exposure_concentration(
        high_area_m2=100.0, medium_area_m2=300.0, low_area_m2=600.0
    )
    assert result["weighted_exposure_m2"] == 340.0
    assert result["high_exposure_share"] == 0.2941
    assert result["area_herfindahl"] == 0.46
    assert result["state"] == "exposure_spread_across_bands"


def test_exposure_concentration_high_band() -> None:
    # Weighted: 900 + 25 + 7.5 = 932.5; high share 900/932.5.
    result = risk.exposure_concentration(high_area_m2=900.0, medium_area_m2=50.0, low_area_m2=50.0)
    assert result["weighted_exposure_m2"] == 932.5
    assert result["high_exposure_share"] == 0.9651
    assert result["state"] == "exposure_concentrated_in_high_band"


def test_maintenance_adequacy_surplus_clears_backlog() -> None:
    # Steady upkeep is 0.8% of 100M = 800000; the 200000
    # surplus clears a 600000 backlog in three years.
    result = economics.maintenance_adequacy(
        replacement_cents=100_000_000,
        annual_budget_cents=1_000_000,
        backlog_cents=600_000,
    )
    assert result["required_annual_cents"] == 800_000
    assert result["adequacy_share"] == 1.25
    assert result["years_to_clear_backlog"] == 3.0
    assert result["state"] == "surplus_retires_backlog"


def test_maintenance_adequacy_below_upkeep() -> None:
    result = economics.maintenance_adequacy(
        replacement_cents=100_000_000,
        annual_budget_cents=700_000,
        backlog_cents=600_000,
    )
    assert result["surplus_cents"] == -100_000
    assert result["years_to_clear_backlog"] is None
    assert result["state"] == "budget_below_steady_state_upkeep"


def test_band_crossing_rating_step_forces_it() -> None:
    # Drift alone: 60 + 2*year reaches 80 in year ten. The
    # rating step of 20 lands in year three: 60 + 6 + 20 = 86.
    result = risk.band_crossing_outlook(
        current_score=60.0,
        annual_drift_points=2.0,
        rating_expiry_year=3,
        rating_points=20.0,
        horizon_years=10,
    )
    assert result == {
        "score_at_horizon": 100.0,
        "years_until_high_band": 3,
        "drift_only_crossing_year": 10,
        "state": "rating_step_forces_crossing",
    }


def test_band_crossing_stays_below_without_step() -> None:
    result = risk.band_crossing_outlook(
        current_score=40.0,
        annual_drift_points=1.0,
        rating_expiry_year=-1,
        rating_points=20.0,
        horizon_years=10,
    )
    assert result["score_at_horizon"] == 50.0
    assert result["years_until_high_band"] is None
    assert result["state"] == "stays_below_high_band"


def test_sinking_fund_flat_prices_and_no_return() -> None:
    # Ten million over ten years with no inflation and no
    # return is a million a year; half that deposit covers
    # exactly half the bill.
    result = economics.renewal_sinking_fund(
        renewal_cost_cents=10_000_000,
        years_until_renewal=10,
        discount_pct=0.0,
        construction_inflation_pct=0.0,
        current_annual_deposit_cents=500_000,
    )
    assert result["required_annual_deposit_cents"] == 1_000_000
    assert result["accumulated_at_current_cents"] == 5_000_000
    assert result["coverage_share"] == 0.5
    assert result["state"] == "fund_well_short_of_renewal"


def test_sinking_fund_discount_shrinks_deposit() -> None:
    # Two years at ten percent: deposit is
    # 10000000 * 0.1 / (1.21 - 1) = 4761905 cents.
    result = economics.renewal_sinking_fund(
        renewal_cost_cents=10_000_000,
        years_until_renewal=2,
        discount_pct=10.0,
        construction_inflation_pct=0.0,
        current_annual_deposit_cents=4_761_905,
    )
    assert result["required_annual_deposit_cents"] == 4_761_905
    assert result["coverage_share"] == 1.0
    assert result["state"] == "fund_on_track_for_renewal"


def test_depreciation_gap_condition_behind_books() -> None:
    # Thirty years into a hundred-year life the books carry
    # 70M of the 100M replacement; inspectors find 40M, so
    # the bridge reads as sixty years old, not thirty.
    result = economics.depreciation_gap(
        replacement_cents=100_000_000,
        depreciated_cents=40_000_000,
        age_years=30.0,
        design_life_years=100.0,
    )
    assert result["straight_line_cents"] == 70_000_000
    assert result["gap_cents"] == -30_000_000
    assert result["implied_age_years"] == 60.0
    assert result["state"] == "condition_well_behind_the_books"


def test_tail_risk_share_concentrated() -> None:
    # Worst ten of a hundred bridges carry 600 of 1000
    # total score: sixty percent in the tail, mean 60
    # against a stock mean of 10.
    result = risk.tail_risk_share(
        worst_decile_score_sum=600.0,
        total_score_sum=1000.0,
        worst_bridge_score=90.0,
        bridges_in_worst_decile=10,
        bridges_total=100,
    )
    assert result["tail_share_of_score"] == 0.6
    assert result["worst_decile_mean_score"] == 60.0
    assert result["tail_to_stock_mean_ratio"] == 6.0
    assert result["state"] == "risk_concentrated_in_worst_decile"


def test_score_stability_band_held_by_paperwork() -> None:
    # Score 85 is high band, but 35 paperwork points hold
    # it there; filing alone drops it to 50, medium.
    result = risk.score_stability(
        risk_score=85.0,
        health_points=30.0,
        traffic_points=10.0,
        overdue_points=15.0,
        rating_points=20.0,
        age_points=10.0,
    )
    assert result["stable_points"] == 50.0
    assert result["score_after_paperwork"] == 50.0
    assert result["state"] == "band_held_by_paperwork_points"


def test_unit_rate_sensitivity_band_wider_than_budget() -> None:
    # 10,000 m2 at 500,000 cents is 5e9 cents; ten percent
    # uncertainty is a 5e8 band against a 4e8 budget.
    result = economics.unit_rate_sensitivity(
        deck_area_m2=10_000.0,
        unit_rate_cents=500_000,
        rate_uncertainty_share=0.1,
        default_rate_share_of_network=0.05,
        annual_budget_cents=400_000_000,
    )
    assert result["uncertainty_band_cents"] == 500_000_000
    assert result["band_share_of_budget"] == 1.25
    assert result["state"] == "rate_uncertainty_wider_than_annual_budget"


def test_deferral_cost_growth_outruns_discount() -> None:
    # Ten percent growth against no discount for five years:
    # 100M * 1.1^5 = 161.051M, a 61 percent premium.
    result = economics.deferral_cost(
        repair_now_cents=100_000_000,
        deterioration_rate_pct_per_year=10.0,
        deferral_years=5.0,
        discount_rate_pct=0.0,
        interim_inspection_cents_per_year=0,
    )
    assert result["future_repair_cents"] == 161_051_000
    assert result["deferral_premium_share"] == 0.6105
    assert result["state"] == "deferral_costs_a_quarter_more"


def test_risk_register_age_high_risk_no_plans() -> None:
    result = risk.risk_register_age(
        bridges_scored=180,
        bridges_total=200,
        median_score_age_days=90.0,
        scores_before_last_inspection_share=0.1,
        high_risk_bridges=20,
        high_risk_with_plan_share=0.3,
    )
    assert result["scored_coverage_share"] == 0.9
    assert result["state"] == "high_risk_bridges_without_plans"


def test_risk_appetite_gap_unreported() -> None:
    result = risk.risk_appetite_gap(
        bridges_above_tolerable_risk=20,
        bridges_total=200,
        years_above_tolerance_median=4.0,
        funded_risk_reduction_share=0.2,
        tolerance_breaches_reported_share=0.3,
    )
    assert result["above_tolerance_share"] == 0.1
    assert result["state"] == "tolerance_breaches_unreported"


def test_discount_rate_sign_flip() -> None:
    result = economics.discount_rate_sensitivity(
        net_present_cents_at_base=10_000_000,
        net_present_cents_at_high=-5_000_000,
        net_present_cents_at_low=20_000_000,
        base_discount_rate_pct=3.5,
        horizon_years=60.0,
    )
    assert result["spread_cents"] == 25_000_000
    assert result["state"] == "discount_rate_chooses_the_answer"


def test_correlated_risk_portfolio_independent_risks_diversify() -> None:
    # Four independent risks: mean 400,000, spread twice
    # one risk's 50,000, and 95% reserve 400,000 plus
    # 1.645 times 100,000.
    result = risk.correlated_risk_portfolio(
        risk_count=4,
        mean_loss_cents=100_000,
        loss_std_cents=50_000,
        correlation_share=0.0,
        confidence_pct=95,
        reserve_cents=600_000,
    )
    assert result["expected_loss_cents"] == 400_000
    assert result["correlated_std_cents"] == 100_000
    assert result["required_reserve_cents"] == 564_500
    assert result["diversification_benefit_cents"] == 100_000
    assert result["state"] == "reserve_covers_correlated_losses"


def test_risk_reserve_drawdown_minimum_is_the_shock_year() -> None:
    result = risk.risk_reserve_drawdown(
        reserve_cents=500_000,
        expected_loss_cents=100_000,
        shock_loss_cents=350_000,
        shock_year=2,
        replenishment_cents=120_000,
        horizon_years=4,
    )
    assert [row["balance_cents"] for row in result["years"]] == [
        520_000,
        290_000,
        310_000,
        330_000,
    ]
    assert result["minimum_balance_cents"] == 290_000
    assert result["state"] == "single_shock_takes_half_the_reserve"


def test_residual_value_scales_remaining_life_by_condition() -> None:
    # 70 of 100 years remain at 80% condition on a
    # 10,000,000 replacement: 5,600,000 of service value
    # plus 5% scrap.
    result = economics.residual_value_at_horizon(
        replacement_cents=10_000_000,
        age_years=30.0,
        design_life_years=100.0,
        condition_index_pct=80.0,
        scrap_share=0.05,
    )
    assert result["remaining_life_years"] == 70.0
    assert result["service_value_cents"] == 5_600_000
    assert result["residual_value_cents"] == 6_100_000
    assert result["state"] == "residual_value_carried_by_service_life"


def test_equivalent_annual_cost_without_discounting() -> None:
    result = economics.equivalent_annual_cost(
        capital_cents=1_000_000,
        annual_maintenance_cents=50_000,
        residual_cents=100_000,
        discount_rate_pct=0.0,
        life_years=20,
    )
    assert result["present_cost_cents"] == 1_900_000
    assert result["equivalent_annual_cents"] == 95_000
    # Lifetime upkeep equals capital exactly, not beyond it.
    assert result["state"] == "annual_cost_comparable_across_options"


def test_competing_hazards_do_not_add() -> None:
    # 1 - 0.9 * 0.8 * 0.7 = 0.496, not the naive 0.6.
    result = risk.competing_hazard_share(
        flood_annual_share=0.1,
        seismic_annual_share=0.2,
        deterioration_annual_share=0.3,
        horizon_years=1,
    )
    assert result["combined_annual_share"] == 0.496
    assert result["naive_sum_share"] == 0.6
    assert result["dominant_hazard"] == "deterioration"
    assert result["state"] == "combined_annual_hazard_above_a_tenth"


def test_mitigation_payback_without_discounting() -> None:
    result = risk.mitigation_payback(
        mitigation_cost_cents=1_000_000,
        annual_risk_reduction_cents=200_000,
        discount_rate_pct=0.0,
        life_years=10,
    )
    assert result["present_benefit_cents"] == 2_000_000
    assert result["benefit_cost_ratio"] == 2.0
    assert result["payback_years"] == 5.0
    assert result["state"] == "risk_reduction_repays_cost_twice"


def test_cost_overrun_forecast_earned_value() -> None:
    # Half the work earned for 600,000 of a 1,000,000
    # budget: CPI 0.8333, forecast 1,200,000.
    result = economics.cost_overrun_forecast(
        budget_cents=1_000_000,
        spent_cents=600_000,
        percent_complete=50.0,
        contingency_cents=100_000,
    )
    assert result["cost_performance_index"] == 0.8333
    assert result["forecast_final_cents"] == 1_200_000
    assert result["state"] == "forecast_overrun_exceeds_contingency"


def test_whole_life_carbon_operational_overtakes() -> None:
    result = economics.whole_life_carbon_cost(
        embodied_tonnes=1000.0,
        annual_operational_tonnes=50.0,
        life_years=40,
        carbon_price_cents_per_tonne=5000,
        replacement_tonnes=0.0,
    )
    assert result["total_tonnes"] == 3000.0
    assert result["carbon_cost_cents"] == 15_000_000
    assert result["operational_share"] == 0.6667
    assert result["state"] == "operational_carbon_overtakes_embodied"


def test_expected_shortfall_beyond_var() -> None:
    result = risk.expected_shortfall_tail(
        value_at_risk_cents=1_000_000,
        tail_mean_cents=1_400_000,
        tail_probability_share=0.05,
        reserve_cents=1_200_000,
    )
    assert result["tail_excess_over_var_cents"] == 400_000
    assert result["annual_tail_expectation_cents"] == 70_000
    assert result["state"] == "reserve_covers_var_not_the_tail"


def test_risk_transfer_insurance_layers() -> None:
    # Severity 1,000,000, deductible 100,000, limit
    # 800,000: 200,000 retained per loss, 20,000 in
    # expectation at 10% probability.
    result = risk.risk_transfer_insurance(
        premium_cents=50_000,
        loss_probability_share=0.1,
        severity_cents=1_000_000,
        deductible_cents=100_000,
        limit_cents=800_000,
    )
    assert result["retained_per_loss_cents"] == 200_000
    assert result["insured_expected_total_cents"] == 70_000
    assert result["uninsured_expected_cents"] == 100_000
    assert result["state"] == "severity_breaches_policy_limit"


def test_inflation_indexation_gap_compounds() -> None:
    # Five years at 10% construction inflation on
    # 1,000,000 is 1,610,510 against an unindexed budget.
    result = economics.inflation_indexation_gap(
        base_cost_cents=1_000_000,
        years=5.0,
        construction_inflation_pct=10.0,
        budget_indexation_pct=0.0,
        contingency_share=0.1,
    )
    assert result["future_cost_cents"] == 1_610_510
    assert result["gap_cents"] == 610_510
    assert result["state"] == "indexation_gap_exceeds_contingency"


def test_option_value_of_waiting() -> None:
    result = economics.option_value_of_waiting(
        cost_now_cents=100_000,
        benefit_now_cents=150_000,
        cost_later_cents=100_000,
        benefit_later_cents=160_000,
        wait_years=2.0,
        discount_rate_pct=0.0,
    )
    assert result["npv_now_cents"] == 50_000
    assert result["option_value_cents"] == 10_000
    assert result["state"] == "waiting_worth_more_than_investing_now"


def test_joint_exceedance_correlation_lifts() -> None:
    # Marginals 0.1 and 0.2 at correlation 0.5: joint
    # 0.02 + 0.5 * sqrt(0.09 * 0.16) = 0.08.
    result = risk.joint_exceedance_probability(
        first_probability_share=0.1,
        second_probability_share=0.2,
        correlation_share=0.5,
        horizon_years=1,
    )
    assert result["joint_annual_share"] == 0.08
    assert result["independent_share"] == 0.02
    assert result["state"] == "correlation_doubles_joint_chance"


def test_risk_reduction_value() -> None:
    # Ten probability points off a 2,000,000 severity
    # for ten years buys 2,000,000 expected benefit.
    result = risk.risk_reduction_value(
        intervention_cost_cents=1_000_000,
        probability_before_share=0.2,
        probability_after_share=0.1,
        severity_cents=2_000_000,
        life_years=10,
    )
    assert result["lifetime_benefit_cents"] == 2_000_000
    assert result["benefit_cost_ratio"] == 2.0
    assert result["state"] == "risk_bought_down_worth_twice_cost"


def test_discounted_payback_years() -> None:
    # 1,000,000 outlay, 200,000 a year at 5%: simple
    # five years, discounted 5.9.
    result = economics.discounted_payback_years(
        initial_cost_cents=1_000_000,
        annual_saving_cents=200_000,
        discount_rate_pct=5.0,
        life_years=20,
    )
    assert result["simple_payback_years"] == 5.0
    assert result["discounted_payback_years"] == 5.9
    assert result["state"] == "payback_well_within_life"


def test_lease_vs_buy() -> None:
    # Lease 150,000 a year for ten years at 5% against
    # buying at 1,000,000 with 200,000 residual.
    result = economics.lease_vs_buy(
        purchase_cents=1_000_000,
        annual_lease_cents=150_000,
        years=10,
        discount_rate_pct=5.0,
        residual_cents=200_000,
    )
    assert result["lease_present_cents"] == 1_158_260
    assert result["buy_present_cents"] == 877_217
    assert result["state"] == "buying_clearly_cheaper"


def test_probable_maximum_loss() -> None:
    # 1-in-100 severity 10,000,000 with 1,000,000
    # deductible and 5,000,000 limit retains 5,000,000.
    result = risk.probable_maximum_loss(
        return_period_years=100,
        severity_cents=10_000_000,
        deductible_cents=1_000_000,
        limit_cents=5_000_000,
    )
    assert result["insured_cents"] == 5_000_000
    assert result["retained_cents"] == 5_000_000
    assert result["state"] == "half_the_loss_retained_after_cover"


def test_diversification_benefit() -> None:
    # Standalone 5,000,000 against portfolio 3,500,000:
    # benefit 30%.
    result = risk.diversification_benefit(
        standalone_risk_cents=5_000_000,
        portfolio_risk_cents=3_500_000,
        largest_single_cents=1_000_000,
    )
    assert result["benefit_share"] == 0.3
    assert result["state"] == "diversification_benefit_moderate"


def test_break_even_utilisation() -> None:
    # Fixed 1,000,000 over contribution 200 breaks even
    # at 5,000 of 10,000 capacity units.
    result = economics.break_even_utilisation(
        fixed_cost_cents=1_000_000,
        price_per_unit_cents=500,
        variable_cost_per_unit_cents=300,
        capacity_units=10_000,
    )
    assert result["break_even_units"] == 5000.0
    assert result["break_even_utilisation_share"] == 0.5
    assert result["state"] == "break_even_workable"


def test_price_elasticity_revenue() -> None:
    # Price up 10%, demand down 5%: elasticity -0.5,
    # revenue up 4.5%.
    result = economics.price_elasticity_revenue(
        price_change_share=0.1,
        demand_change_share=-0.05,
        current_revenue_cents=1_000_000,
    )
    assert result["elasticity"] == -0.5
    assert result["revenue_change_share"] == 0.045
    assert result["new_revenue_cents"] == 1_045_000


def test_scenario_weighted_loss() -> None:
    # 70% mild at 1,000,000, 20% severe at 5,000,000,
    # 10% extreme at 20,000,000: expected 3,700,000.
    result = risk.scenario_weighted_loss(
        mild_probability_share=0.7,
        severe_probability_share=0.2,
        mild_loss_cents=1_000_000,
        severe_loss_cents=5_000_000,
        extreme_loss_cents=20_000_000,
    )
    assert result["expected_loss_cents"] == 3_700_000
    assert result["extreme_probability_share"] == 0.1
    assert result["state"] == "expectation_carried_by_extreme_scenario"


def test_insurance_layer_price() -> None:
    # Two percent chance of a 3,000,000 layer loss:
    # pure 60,000, loaded 75,000 at 25%.
    result = risk.insurance_layer_price(
        attachment_cents=1_000_000,
        limit_cents=5_000_000,
        annual_probability_share=0.02,
        mean_excess_cents=3_000_000,
        loading_share=0.25,
    )
    assert result["pure_premium_cents"] == 60_000
    assert result["loaded_premium_cents"] == 75_000
    assert result["state"] == "layer_pricing_workable"


def test_working_capital_cycle() -> None:
    # 45 receivable plus 10 inventory minus 30 payable
    # days at 100,000 a day ties 2,500,000.
    result = economics.working_capital_cycle(
        receivable_days=45.0,
        inventory_days=10.0,
        payable_days=30.0,
        daily_cost_cents=100_000,
    )
    assert result["cash_cycle_days"] == 25.0
    assert result["capital_tied_cents"] == 2_500_000
    assert result["state"] == "working_capital_workable"


def test_depreciation_tax_shield() -> None:
    # 10,000,000 over ten years at 25% tax shields
    # 250,000 a year; present value at 5% is 1,930,434.
    result = economics.depreciation_tax_shield(
        asset_cost_cents=10_000_000,
        life_years=10,
        tax_rate_share=0.25,
        discount_rate_pct=5.0,
    )
    assert result["annual_shield_cents"] == 250_000
    assert result["present_value_cents"] == 1_930_434
    assert result["state"] == "shield_modest_share_of_cost"


def test_risk_appetite_utilisation() -> None:
    # Seven plus two against a ten limit: ninety
    # percent used, one unit of headroom.
    result = risk.risk_appetite_utilisation(
        appetite_limit_cents=10_000_000,
        current_exposure_cents=7_000_000,
        planned_exposure_cents=2_000_000,
    )
    assert result["utilisation_share"] == 0.9
    assert result["headroom_cents"] == 1_000_000
    assert result["state"] == "exposure_within_appetite"


def test_bow_tie_barrier_effect() -> None:
    # Ten percent initiating chance through two
    # barriers failing a fifth of the time: residual
    # 0.4% of a 10,000,000 consequence.
    result = risk.bow_tie_barrier_effect(
        initiating_probability_share=0.1,
        barrier_failure_share=0.2,
        consequence_cents=10_000_000,
        barriers=2,
    )
    assert result["residual_probability_share"] == 0.004
    assert result["expected_loss_cents"] == 40_000
    assert result["state"] == "residual_risk_workable"


def test_cost_of_delay() -> None:
    # 500,000 user plus 100,000 overhead for thirty
    # days at 10% escalation: 19,800,000.
    result = economics.cost_of_delay(
        daily_user_cost_cents=500_000,
        delay_days=30,
        escalation_share=0.1,
        daily_overhead_cents=100_000,
    )
    assert result["daily_burn_cents"] == 600_000
    assert result["total_delay_cost_cents"] == 19_800_000
    assert result["state"] == "user_cost_dominates_delay"


def test_tender_spread() -> None:
    result = economics.tender_spread(
        lowest_bid_cents=8_000_000,
        median_bid_cents=10_000_000,
        estimate_cents=9_000_000,
        bids=5,
    )
    assert result["low_to_median_share"] == 0.8
    assert result["state"] == "tender_spread_ordinary"


def test_risk_velocity() -> None:
    result = risk.risk_velocity(
        impact_cents=3_000_000,
        onset_days=30,
        response_days=45,
    )
    assert result["daily_impact_cents"] == 100_000
    assert result["state"] == "response_slower_than_onset"


def test_contingency_adequacy() -> None:
    # Budget 95 between p50 80 and p80 100 funds
    # three quarters of the spread.
    result = risk.contingency_adequacy(
        p50_cents=80_000_000,
        p80_cents=100_000_000,
        budget_cents=95_000_000,
    )
    assert result["adequacy_share"] == 0.75
    assert result["state"] == "contingency_partly_funded"


def test_bid_bond_cost() -> None:
    # Five percent bond on 100m at one percent for
    # two years: premium 100,000.
    result = economics.bid_bond_cost(
        contract_cents=100_000_000,
        bond_share=0.05,
        duration_months=24,
        annual_premium_share=0.01,
    )
    assert result["premium_cents"] == 100_000
    assert result["state"] == "bond_cost_ordinary"


def test_retention_carrying_cost() -> None:
    result = economics.retention_carrying_cost(
        contract_cents=100_000_000,
        retention_share=0.05,
        defects_liability_months=12,
        finance_rate_share=0.06,
    )
    assert result["carrying_cost_cents"] == 300_000
    assert result["state"] == "retention_cost_ordinary"


def test_risk_appetite_breach() -> None:
    result = risk.risk_appetite_breach(
        exposure_cents=12_000_000,
        appetite_cents=10_000_000,
        tolerance_cents=15_000_000,
    )
    assert result["appetite_utilisation"] == 1.2
    assert result["state"] == "above_appetite_within_tolerance"


def test_control_effectiveness() -> None:
    # Loss cut from 10m to 4m for 2m of control:
    # benefit-cost ratio three.
    result = risk.control_effectiveness(
        inherent_loss_cents=10_000_000,
        residual_loss_cents=4_000_000,
        control_cost_cents=2_000_000,
    )
    assert result["benefit_cost_ratio"] == 3.0
    assert result["state"] == "control_highly_effective"


def test_early_payment_discount() -> None:
    # Two percent for thirty days annualises to
    # about 24.8 percent.
    result = economics.early_payment_discount(
        invoice_cents=10_000_000,
        discount_share=0.02,
        days_early=30,
        finance_rate_share=0.06,
    )
    assert result["discount_cents"] == 200_000
    assert result["annualised_yield_share"] == 0.2483
    assert result["state"] == "discount_worth_taking"


def test_framework_calloff_value() -> None:
    result = economics.framework_calloff_value(
        framework_cents=100_000_000,
        called_off_cents=20_000_000,
        years_elapsed=2.0,
        years_total=4.0,
    )
    assert result["utilisation_share"] == 0.2
    assert result["state"] == "calloff_far_behind_term"


def test_tail_dependence() -> None:
    # Marginal ten percent, joint six percent:
    # six times the independence expectation.
    result = risk.tail_dependence(
        joint_exceedance_share=0.06,
        marginal_exceedance_share=0.1,
    )
    assert result["dependence_multiple"] == 6.0
    assert result["state"] == "tail_dependence_severe"


def test_risk_transfer_price() -> None:
    result = risk.risk_transfer_price(
        expected_loss_cents=2_000_000,
        premium_cents=3_000_000,
        capital_relief_cents=6_000_000,
    )
    assert result["loading_multiple"] == 1.5
    assert result["state"] == "transfer_price_workable"


def test_variation_rate_check() -> None:
    result = economics.variation_rate_check(
        contract_cents=100_000_000,
        variations_cents=25_000_000,
        variations_count=25,
    )
    assert result["variation_share"] == 0.25
    assert result["average_variation_cents"] == 1_000_000
    assert result["state"] == "variations_fifth_of_contract"


def test_provisional_sum_drawdown() -> None:
    result = economics.provisional_sum_drawdown(
        provisional_cents=10_000_000,
        drawn_cents=8_000_000,
        work_complete_share=0.4,
    )
    assert result["drawdown_share"] == 0.8
    assert result["state"] == "drawdown_far_ahead_of_progress"


def test_concentration_limit() -> None:
    result = risk.concentration_limit(
        largest_exposure_cents=30_000_000,
        total_exposure_cents=100_000_000,
        limit_share=0.25,
    )
    assert result["largest_share"] == 0.3
    assert result["state"] == "concentration_limit_breached"


def test_stress_loss_ratio() -> None:
    result = risk.stress_loss_ratio(
        stressed_loss_cents=12_000_000,
        expected_loss_cents=2_000_000,
        capital_cents=20_000_000,
    )
    assert result["stress_multiple"] == 6.0
    assert result["state"] == "stress_five_times_expected"


def test_daywork_share() -> None:
    result = economics.daywork_share(
        daywork_cents=8_000_000,
        contract_cents=100_000_000,
        daywork_hours=1000.0,
    )
    assert result["daywork_share"] == 0.08
    assert result["implied_rate_cents_per_hour"] == 8000
    assert result["state"] == "daywork_share_material"


def test_preliminaries_share() -> None:
    result = economics.preliminaries_share(
        preliminaries_cents=15_000_000,
        contract_cents=100_000_000,
        duration_months=10,
    )
    assert result["monthly_preliminaries_cents"] == 1_500_000
    assert result["state"] == "preliminaries_share_high"


def test_model_risk_tier() -> None:
    result = risk.model_risk_tier(
        model_impact_cents=50_000_000,
        model_complexity_score=8.0,
        validation_age_months=30,
    )
    assert result["risk_score"] == 28.0
    assert result["state"] == "complex_model_validation_stale"


def test_third_party_dependency() -> None:
    result = risk.third_party_dependency(
        critical_suppliers=20,
        single_source_suppliers=12,
        exit_plan_share=0.25,
    )
    assert result["single_source_share"] == 0.6
    assert result["state"] == "single_source_without_exit_plans"


def test_claim_settlement_ratio() -> None:
    result = economics.claim_settlement_ratio(
        claimed_cents=20_000_000,
        settled_cents=8_000_000,
        claim_cost_cents=2_000_000,
    )
    assert result["recovery_share"] == 0.4
    assert result["net_recovery_cents"] == 6_000_000
    assert result["state"] == "claim_recovery_workable"


def test_insurance_deductible_tradeoff() -> None:
    result = economics.insurance_deductible_tradeoff(
        premium_saving_cents=1_000_000,
        deductible_increase_cents=5_000_000,
        claim_probability_share=0.1,
    )
    assert result["expected_retained_cents"] == 500_000
    assert result["state"] == "deductible_trade_pays_well"


def test_contingency_release() -> None:
    result = risk.contingency_release(
        contingency_cents=10_000_000,
        released_cents=6_000_000,
        risks_retired_share=0.3,
    )
    assert result["release_share"] == 0.6
    assert result["state"] == "contingency_released_ahead_of_risks"


def test_risk_register_ageing() -> None:
    result = risk.risk_register_ageing(
        risks_total=80,
        risks_stale=10,
        median_review_age_days=400.0,
    )
    assert result["stale_share"] == 0.125
    assert result["state"] == "median_review_a_year_old"


def test_subcontract_share() -> None:
    result = economics.subcontract_share(
        subcontract_cents=85_000_000,
        contract_cents=100_000_000,
        tiers=3,
    )
    assert result["subcontract_share"] == 0.85
    assert result["state"] == "contract_mostly_subcontracted"


def test_plant_utilisation() -> None:
    result = economics.plant_utilisation(
        plant_hours_available=1000.0,
        plant_hours_used=600.0,
        hire_rate_cents_per_hour=5000,
    )
    assert result["utilisation_share"] == 0.6
    assert result["idle_cost_cents"] == 2_000_000
    assert result["state"] == "plant_utilisation_workable"


def test_single_point_of_failure() -> None:
    result = risk.single_point_of_failure(
        critical_components=8,
        redundant_components=3,
        failure_probability_share=0.1,
    )
    assert result["exposed_components"] == 5
    assert result["state"] == "many_single_points_of_failure"


def test_cascade_failure_reach() -> None:
    result = risk.cascade_failure_reach(
        initial_failures=2,
        total_components=20,
        coupling_share=0.5,
    )
    assert result["expected_failures"] == 11.0
    assert result["state"] == "cascade_reaches_half_system"


def test_materials_waste_cost() -> None:
    result = economics.materials_waste_cost(
        materials_cents=10_000_000,
        waste_share=0.18,
        benchmark_waste_share=0.05,
    )
    assert result["waste_cost_cents"] == 1_800_000
    assert result["state"] == "waste_far_above_benchmark"


def test_rework_cost_share() -> None:
    result = economics.rework_cost_share(
        rework_cents=3_000_000,
        contract_cents=100_000_000,
        defects_found=60,
    )
    assert result["rework_share"] == 0.03
    assert result["cost_per_defect_cents"] == 50_000
    assert result["state"] == "rework_material"


def test_warning_time_adequacy() -> None:
    result = risk.warning_time_adequacy(
        warning_hours=6.0,
        response_hours=4.0,
        evacuation_hours=4.0,
    )
    assert result["margin_hours"] == -2.0
    assert result["state"] == "warning_shorter_than_response_need"


def test_detour_consequence() -> None:
    result = risk.detour_consequence(
        detour_km=25.0,
        vehicles_per_day=4000,
        closure_days=30,
    )
    assert result["vehicle_km"] == 3_000_000.0
    assert result["state"] == "detour_burden_material"


def test_insurance_premium_rate() -> None:
    result = economics.insurance_premium_rate(
        premium_cents=4_000_000,
        contract_cents=100_000_000,
        claims_cents=2_000_000,
    )
    assert result["premium_rate"] == 0.04
    assert result["state"] == "premium_rate_high"


def test_bond_cost_rate() -> None:
    result = economics.bond_cost_rate(
        bond_cents=10_000_000,
        fee_cents=200_000,
        duration_months=12,
    )
    assert result["annual_fee_rate"] == 0.02
    assert result["state"] == "bond_fee_material"


def test_replacement_value_missing_bridge(store: Store) -> None:
    import pytest

    from spanmark.errors import NotFoundError

    with pytest.raises(NotFoundError, match="bridge 999 not found"):
        economics.replacement_value(store, 999)


def test_maintenance_adequacy_no_backlog() -> None:
    result = economics.maintenance_adequacy(
        replacement_cents=100_000_000, annual_budget_cents=1_000_000, backlog_cents=0
    )
    assert result["required_annual_cents"] == 800_000
    assert result["surplus_cents"] == 200_000
    assert result["years_to_clear_backlog"] == 0.0
    assert result["state"] == "upkeep_funded_no_backlog"


def test_equivalent_annual_cost_discounted() -> None:
    result = economics.equivalent_annual_cost(
        capital_cents=10_000_000,
        annual_maintenance_cents=100_000,
        residual_cents=1_000_000,
        discount_rate_pct=5.0,
        life_years=20,
    )
    assert result["present_cost_cents"] == 10_869_332
    assert result["state"] == "annual_cost_comparable_across_options"


def test_discounted_payback_bands() -> None:
    undiscounted = economics.discounted_payback_years(
        initial_cost_cents=1_000_000,
        annual_saving_cents=200_000,
        discount_rate_pct=0.0,
        life_years=20,
    )
    assert undiscounted["discounted_payback_years"] == 5.0
    assert undiscounted["state"] == "payback_well_within_life"
    never = economics.discounted_payback_years(
        initial_cost_cents=1_000_000,
        annual_saving_cents=40_000,
        discount_rate_pct=5.0,
        life_years=20,
    )
    assert never["discounted_payback_years"] is None
    assert never["state"] == "never_pays_back_discounted"
