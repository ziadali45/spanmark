from __future__ import annotations

from spanmark import analytics, closures, defects, inspections, traffic
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_defect_recurrence(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    for discovered in ("2024-01-01", "2025-01-01"):
        defects.report_defect(
            store,
            actor=ACTOR,
            element_id=element["id"],
            category="crack",
            severity=3,
            discovered_on=discovered,
            description="Crack",
        )
    rows = analytics.defect_recurrence(store)
    assert rows[0]["occurrences"] == 2
    assert rows[0]["category"] == "crack"
    ageing = analytics.defect_ageing(store, as_of="2026-01-01")
    buckets = {row["bucket"]: row["defects"] for row in ageing}
    assert buckets["over_a_year"] == 2


def test_condition_trend_changes(store: Store) -> None:
    bridge = make_bridge(store)
    for scheduled, completed, condition in (
        ("2022-01-10", "2022-01-20", 8),
        ("2024-01-10", "2024-01-20", 6),
    ):
        inspection = inspections.schedule_inspection(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="routine",
            inspector="ivy",
            scheduled_on=scheduled,
            due_on=scheduled,
        )
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on=completed,
            condition=condition,
        )
    trend = analytics.condition_trend(store, bridge["id"])
    assert [row["condition"] for row in trend] == [8, 6]
    assert trend[0]["change"] is None
    assert trend[1]["change"] == -2


def test_condition_transitions_counts_exits(store: Store) -> None:
    bridge = make_bridge(store)
    history = (
        ("2020-01-10", 8),
        ("2021-01-10", 8),
        ("2022-01-10", 6),
        ("2023-01-10", 6),
        ("2024-01-10", 5),
    )
    for day, condition in history:
        inspection = inspections.schedule_inspection(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="routine",
            inspector="ivy",
            scheduled_on=day,
            due_on=day,
        )
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on=day,
            condition=condition,
        )
    result = analytics.condition_transitions(store, bridge["id"])
    assert result["completed_inspections"] == 5
    assert result["transitions"] == 4
    by_from = {row["from_condition"]: row for row in result["matrix"]}
    assert by_from[8]["inspections"] == 2
    assert by_from[8]["held_share"] == 0.5
    assert by_from[8]["worsened_share"] == 0.5
    assert by_from[8]["worst_drop"] == 2
    assert by_from[8]["to"] == [
        {"condition": 8, "count": 1},
        {"condition": 6, "count": 1},
    ]
    assert by_from[6]["held_share"] == 0.5
    assert by_from[6]["worst_drop"] == 1
    assert 5 not in by_from


def test_estimate_accuracy_empty(store: Store) -> None:
    result = analytics.estimate_accuracy(store)
    assert result["completed"] == 0
    assert result["variance_pct"] is None


def test_closure_impact_uses_traffic(store: Store) -> None:
    bridge = make_bridge(store)
    traffic.record_count(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        counted_on="2026-01-01",
        vehicles_per_day=5000,
        trucks_pct=10.0,
        method="automatic",
    )
    closure = closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="lane",
        starts_on="2026-04-01",
        ends_on="2026-04-03",
        reason="Survey",
    )
    impact = analytics.closure_impact(store, closure["id"])
    assert impact["days"] == 3
    assert impact["vehicle_days_affected"] == 15000


def test_inspection_latency_median_and_share(store: Store) -> None:
    bridge = make_bridge(store)
    for due, completed in (("2024-01-10", "2024-01-10"), ("2024-06-10", "2024-07-10")):
        inspection = inspections.schedule_inspection(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="routine",
            inspector="ivy",
            scheduled_on=due,
            due_on=due,
        )
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on=completed,
            condition=7,
        )
    result = analytics.inspection_latency(store)
    assert result["completed"] == 2
    assert result["on_time_share"] == 0.5
    routine = result["by_kind"][0]
    assert routine["median_late_days"] == 15.0
    assert routine["worst_late_days"] == 30


def test_defect_severity_mix_shares(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    for severity in (4, 2, 2):
        defects.report_defect(
            store,
            actor=ACTOR,
            element_id=element["id"],
            category="crack",
            severity=severity,
            discovered_on="2025-01-01",
            description="Crack",
        )
    result = analytics.defect_severity_mix(store)
    assert result["open_defects"] == 3
    assert result["severe_share"] == 0.3333
    assert result["bands"][0]["severity"] == 4


def test_cycle_time_empty(store: Store) -> None:
    result = analytics.work_order_cycle_time(store)
    assert result["completed"] == 0
    assert result["by_priority"] == []


def test_contingency_from_estimate_history() -> None:
    # Mean 5% plus 1.282 * 10% spread = 17.82% at 90%.
    result = analytics.contingency_allowance(
        base_estimate_cents=1_000_000,
        mean_variance_pct=5.0,
        variance_std_pct=10.0,
        confidence_pct=90,
        completed_orders=40,
    )
    assert result["allowance_pct"] == 17.82
    assert result["allowance_cents"] == 178_200
    assert result["budget_cents"] == 1_178_200
    assert result["state"] == "allowance_from_estimate_history"


def test_contingency_refuses_thin_history() -> None:
    result = analytics.contingency_allowance(
        base_estimate_cents=1_000_000,
        mean_variance_pct=5.0,
        variance_std_pct=10.0,
        confidence_pct=90,
        completed_orders=3,
    )
    assert result["state"] == "too_few_completed_orders_to_price"


def test_defect_queue_shrinks_to_target() -> None:
    # Net minus four a month: eighty excess defects take
    # twenty months, and twelve months leaves seventy-two.
    result = analytics.defect_queue_outlook(
        open_defects=120,
        arrivals_per_month=10.0,
        closures_per_month=14.0,
        target_open_defects=40,
    )
    assert result == {
        "net_change_per_month": -4.0,
        "months_to_target": 20.0,
        "open_after_twelve_months": 72.0,
        "closure_share_of_arrivals": 1.4,
        "state": "queue_shrinking_toward_target",
    }


def test_defect_queue_grows_when_closures_lag() -> None:
    result = analytics.defect_queue_outlook(
        open_defects=120,
        arrivals_per_month=15.0,
        closures_per_month=10.0,
        target_open_defects=40,
    )
    assert result["months_to_target"] is None
    assert result["open_after_twelve_months"] == 180.0
    assert result["state"] == "queue_growing_away_from_target"


def test_detection_sample_size_for_five_percent_prevalence() -> None:
    # ln(0.05) / ln(0.95) = 58.4, so 59 clean elements are
    # needed before a clean sample means 95% confidence.
    result = analytics.detection_sample_size(
        defect_prevalence_share=0.05,
        confidence_share=0.95,
        elements_available=400,
    )
    assert result["required_sample"] == 59
    assert result["inspected_share"] == 0.1475
    assert result["achieved_confidence_share"] == 0.9515
    assert result["state"] == "sample_sized_for_prevalence"


def test_count_reliability_stale_against_growth() -> None:
    # Ten years at 3% growth drifts traffic by 34.39%;
    # a one-day manual count cannot carry that.
    result = traffic.count_reliability(
        count_age_years=10.0,
        count_duration_days=1.0,
        seasonal_factor_applied=0,
        method_is_automatic=0,
        annual_growth_pct=3.0,
    )
    assert result["traffic_drift_share"] == 0.3439
    assert result["state"] == "count_stale_against_growth_recount"


def test_latency_profile_median_flatters_tail() -> None:
    result = analytics.latency_profile(
        median_days=20.0,
        p90_days=200.0,
        target_days=30.0,
        share_over_target=0.3,
        oldest_open_days=250.0,
    )
    assert result["tail_to_median_ratio"] == 10.0
    assert result["state"] == "median_flatters_a_long_tail"


def test_heavy_vehicle_burden_overloading() -> None:
    result = traffic.heavy_vehicle_burden(
        trucks_per_day=2_000.0,
        vehicles_per_day=10_000.0,
        mean_truck_axles=4.5,
        overloaded_share=0.15,
        design_esals_per_day=1_000.0,
        actual_esals_per_day=2_500.0,
    )
    assert result["truck_share"] == 0.2
    assert result["design_consumption_ratio"] == 2.5
    assert result["state"] == "overloading_consuming_fatigue_life_enforce"


def test_traffic_growth_risk_saturation() -> None:
    result = traffic.traffic_growth_risk(
        current_vehicles_per_day=40_000.0,
        annual_growth_share=0.03,
        capacity_vehicles_per_day=50_000.0,
        freight_growth_share=0.03,
        years_to_capacity_planned=20.0,
    )
    assert result["years_to_capacity"] == 7.55
    assert result["state"] == "saturation_before_planned_date"


def test_recurrence_watch_interval_uses_posterior_uncertainty() -> None:
    # Prior 0.2/year worth five years is one pseudo-event;
    # three events in ten years give alpha 4 over beta 15.
    # No event in two years is (15/17)^4, and the interval
    # carrying a 20% predictive chance is 0.8606 years.
    result = analytics.recurrence_watch_interval(
        observed_events=3,
        exposure_years=10.0,
        prior_rate_per_year=0.2,
        prior_strength_years=5.0,
        target_probability_share=0.2,
        horizon_years=2.0,
    )
    assert result["posterior_rate_per_year"] == 0.2667
    assert result["probability_within_horizon_share"] == 0.3939
    assert result["watch_interval_years"] == 0.8606
    assert result["evidence_share"] == 0.6667
    assert result["state"] == "watch_interval_from_recurrence_evidence"


def test_recurrence_watch_interval_refuses_empty_evidence() -> None:
    result = analytics.recurrence_watch_interval(
        observed_events=0,
        exposure_years=4.0,
        prior_rate_per_year=0.0,
        prior_strength_years=5.0,
        target_probability_share=0.2,
        horizon_years=2.0,
    )
    assert result["watch_interval_years"] is None
    assert result["state"] == "no_prior_or_observed_recurrence_evidence"


def test_estimate_bias_correction_contingency_short() -> None:
    # Actuals run 1.2x estimates; a 10% contingency on a
    # 1,000,000 proposal budgets 1,100,000 against a
    # corrected 1,200,000.
    result = analytics.estimate_bias_correction(
        estimates_count=25,
        mean_actual_to_estimate_ratio=1.2,
        ratio_std=0.1,
        proposed_estimate_cents=1_000_000,
        contingency_share=0.1,
    )
    assert result["corrected_estimate_cents"] == 1_200_000
    assert result["upper_outcome_cents"] == 1_364_500
    assert result["shortfall_against_corrected_cents"] == 100_000
    assert result["state"] == "contingency_does_not_cover_known_bias"


def test_defect_concentration_effective_bridges() -> None:
    result = analytics.defect_concentration(
        herfindahl_share=0.25,
        largest_bridge_share=0.4,
        bridges_with_defects=20,
        total_defects=100,
    )
    assert result["effective_bridge_count"] == 4.0
    assert result["largest_bridge_defects"] == 40.0
    assert result["state"] == "defects_concentrated_on_few_bridges"


def test_survival_estimate_with_censoring() -> None:
    # 10 failures among 200 at risk: survival 95%, and
    # 170 remain at risk after 20 censored.
    result = analytics.survival_estimate(
        at_risk_start=200,
        failures=10,
        censored=20,
        interval_years=5.0,
    )
    assert result["survival_share"] == 0.95
    assert result["greenwood_std"] == 0.0154
    assert result["still_at_risk"] == 170
    assert result["state"] == "survival_estimate_workable"


def test_regression_to_mean_free_gain() -> None:
    # Selected at 50 against population 70 with 80%
    # reliability: expected retest 54 with no treatment.
    result = analytics.regression_to_mean_check(
        selected_mean_index=50.0,
        population_mean_index=70.0,
        reliability_share=0.8,
        threshold_index=60.0,
    )
    assert result["expected_retest_index"] == 54.0
    assert result["free_gain_points"] == 4.0
    assert result["state"] == "regression_effect_small"


def test_false_discovery_estimate() -> None:
    # 100 tests, 10% true effects, alpha 5%: expected
    # false positives 4.5 among 20 significant.
    result = analytics.false_discovery_estimate(
        tests_run=100,
        significant_results=20,
        alpha_share=0.05,
        true_effect_share=0.1,
    )
    assert result["expected_false_positives"] == 4.5
    assert result["false_discovery_share"] == 0.225
    assert result["state"] == "false_discovery_share_material"


def test_inter_rater_agreement_kappa() -> None:
    # Observed 85% against chance 50%: kappa 0.7.
    result = analytics.inter_rater_agreement(
        observed_agreement_share=0.85,
        chance_agreement_share=0.5,
        ratings=200,
    )
    assert result["kappa"] == 0.7
    assert result["state"] == "inspector_agreement_substantial"


def test_effect_size_estimate() -> None:
    # Eight points on a pooled std of ten: d 0.8.
    result = analytics.effect_size_estimate(
        mean_before=70.0,
        mean_after=78.0,
        pooled_std=10.0,
        samples_each=50,
    )
    assert result["cohens_d"] == 0.8
    assert result["state"] == "effect_large_in_standard_deviations"


def test_multiple_comparison_threshold() -> None:
    # Twenty tests at family 5%: Bonferroni 0.0025,
    # uncorrected family error 64.15%.
    result = analytics.multiple_comparison_threshold(
        tests_run=20,
        family_alpha_share=0.05,
    )
    assert result["bonferroni_alpha_share"] == 0.0025
    assert result["uncorrected_family_error_share"] == 0.6415
    assert result["state"] == "uncorrected_family_error_over_half"


def test_odds_ratio_estimate() -> None:
    # Thirty of a hundred exposed against ten of a
    # hundred unexposed: odds ratio 3.8571.
    result = analytics.odds_ratio_estimate(
        exposed_cases=30,
        exposed_total=100,
        unexposed_cases=10,
        unexposed_total=100,
    )
    assert result["odds_ratio"] == 3.8571
    assert result["state"] == "exposure_triples_defect_odds"


def test_attributable_fraction() -> None:
    # Risk 30% exposed against 10% unexposed at half
    # prevalence: two thirds among exposed, half in
    # the population.
    result = analytics.attributable_fraction(
        risk_exposed_share=0.3,
        risk_unexposed_share=0.1,
        exposure_prevalence_share=0.5,
    )
    assert result["relative_risk"] == 3.0
    assert result["attributable_among_exposed_share"] == 0.6667
    assert result["attributable_population_share"] == 0.5


def test_market_concentration() -> None:
    result = analytics.market_concentration(
        largest_share=0.3,
        top_four_share=0.7,
        participants=20,
    )
    assert result["rest_share"] == 0.3
    assert result["state"] == "concentration_moderate"


def test_percentile_rank() -> None:
    # Eighty against mean seventy, std ten: z one,
    # percentile 84.13.
    result = analytics.percentile_rank(
        value=80.0,
        mean_value=70.0,
        std_value=10.0,
    )
    assert result["z_score"] == 1.0
    assert result["percentile"] == 84.13
    assert result["state"] == "within_normal_spread"


def test_sampling_precision() -> None:
    # Half of four hundred: standard error 0.025.
    result = analytics.sampling_precision(
        proportion=0.5,
        sample_size=400,
    )
    assert result["standard_error"] == 0.025
    assert result["margin_95"] == 0.049
    assert result["state"] == "sample_precision_adequate"


def test_multiple_comparisons() -> None:
    # Twenty tests at five percent expect one false
    # positive and a 64.15% familywise error.
    result = analytics.multiple_comparisons(
        tests_run=20,
        alpha=0.05,
    )
    assert result["expected_false_positives"] == 1.0
    assert result["familywise_error_share"] == 0.6415
    assert result["state"] == "false_alarm_more_likely_than_not"


def test_winsorised_mean_check() -> None:
    result = analytics.winsorised_mean_check(
        raw_mean=12.0,
        winsorised_mean=10.0,
        sample_std=4.0,
    )
    assert result["pull_in_std"] == 0.5
    assert result["state"] == "outliers_drag_mean_heavily"


def test_missingness_bias() -> None:
    # Twenty percent missing at double the observed
    # rate moves the headline two points.
    result = analytics.missingness_bias(
        missing_share=0.2,
        observed_rate=0.1,
        missing_rate_assumed=0.2,
    )
    assert result["blended_rate"] == 0.12
    assert result["state"] == "missingness_bias_small"


def test_calibration_slope() -> None:
    result = analytics.calibration_slope(
        predicted_spread=10.0,
        observed_spread=16.0,
    )
    assert result["calibration_slope"] == 1.6
    assert result["state"] == "outcomes_wider_than_predicted"


def test_base_rate_neglect() -> None:
    # Sensitivity 0.9, false positives 0.05,
    # prevalence 0.01: most flags are false.
    result = analytics.base_rate_neglect(
        test_sensitivity_share=0.9,
        false_positive_share=0.05,
        prevalence_share=0.01,
    )
    assert result["posterior_share"] == 0.1538
    assert result["state"] == "most_flags_false_alarms"


def test_interquartile_check() -> None:
    result = analytics.interquartile_check(
        first_quartile=10.0,
        median_value=12.0,
        third_quartile=20.0,
    )
    assert result["interquartile_range"] == 10.0
    assert result["median_position"] == 0.2
    assert result["state"] == "median_low_in_range_right_skew"


def test_entropy_check() -> None:
    result = analytics.entropy_check(
        categories=10,
        largest_share=0.35,
    )
    assert result["concentration_multiple"] == 3.5
    assert result["state"] == "concentration_triple_uniform"


def test_coefficient_of_variation() -> None:
    result = analytics.coefficient_of_variation(
        mean_value=50.0,
        std_value=30.0,
    )
    assert result["coefficient"] == 0.6
    assert result["state"] == "relative_spread_high"


def test_trimmed_share_check() -> None:
    result = analytics.trimmed_share_check(
        observations=200,
        trimmed=34,
        trim_share_each_tail=0.05,
    )
    assert result["actual_trim_share"] == 0.17
    assert result["state"] == "trimmed_far_more_than_declared"


def test_gini_concentration() -> None:
    result = analytics.gini_concentration(
        gini_coefficient=0.65,
        participants=50,
    )
    assert result["equal_share"] == 0.02
    assert result["state"] == "shares_highly_unequal"


def test_top_decile_share() -> None:
    result = analytics.top_decile_share(
        top_decile_value=45.0,
        total_value=100.0,
    )
    assert result["top_decile_share"] == 0.45
    assert result["state"] == "top_decile_holds_third"


def test_regression_dilution() -> None:
    result = analytics.regression_dilution(
        measurement_error_variance=60.0,
        true_variance=40.0,
    )
    assert result["reliability_ratio"] == 0.4
    assert result["state"] == "measurement_error_dominates"


def test_simpson_paradox_check() -> None:
    result = analytics.simpson_paradox_check(
        aggregate_rate_share=0.7,
        subgroup_rate_share=0.45,
    )
    assert result["rate_gap"] == 0.25
    assert result["state"] == "aggregate_far_from_subgroups"


def test_outlier_leverage() -> None:
    result = analytics.outlier_leverage(
        leverage_share=0.2,
        predictors=4,
        observations=100,
    )
    assert result["average_leverage"] == 0.05
    assert result["state"] == "leverage_triple_average"


def test_cooks_distance_check() -> None:
    result = analytics.cooks_distance_check(
        cooks_distance=0.5,
        observations=100,
    )
    assert result["threshold"] == 0.04
    assert result["state"] == "observation_influential"


def test_defect_queue_at_target() -> None:
    result = analytics.defect_queue_outlook(
        open_defects=40, arrivals_per_month=5.0, closures_per_month=8.0, target_open_defects=50
    )
    assert result["months_to_target"] == 0.0
    assert result["state"] == "already_at_or_below_target"


def test_cycle_time_measured(store: Store) -> None:
    from spanmark import budgets, contractors, work_orders

    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store, actor=ACTOR, fiscal_year=2026, category="rehabilitation", allocated_cents=1_000_000
    )
    contractor = contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry="2027-12-31",
    )
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-1",
        bridge_id=bridge["id"],
        title="Repair",
        priority="high",
        estimated_cents=100_000,
        budget_id=budget["id"],
        planned_start="2026-03-01",
        planned_end="2026-03-10",
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    work_orders.assign_contractor(
        store,
        actor=ACTOR,
        order_id=order["id"],
        contractor_id=contractor["id"],
        start_on="2026-03-01",
    )
    work_orders.start_work_order(store, actor=ACTOR, order_id=order["id"])
    work_orders.complete_work_order(
        store, actor=ACTOR, order_id=order["id"], actual_cents=110_000, completed_on="2026-03-15"
    )
    result = analytics.work_order_cycle_time(store)
    assert result["completed"] == 1
    assert result["state"] == "cycle_time_measured"
    priority = result["by_priority"][0]
    assert priority["planned_days"] == 10
    assert priority["actual_days"] == 15
    assert priority["state"] == "priority_overruns_window"
