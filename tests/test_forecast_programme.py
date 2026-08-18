from __future__ import annotations

import pytest

from spanmark import forecast, inspections, programme
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_project_states_one_year_deck() -> None:
    # Deck rate 3%: moves are 70*.03=2.1, 20*.03=0.6, 8*.03=0.24.
    projected = forecast.project_states("deck", 70.0, 20.0, 8.0, 2.0, 1)
    assert projected == {"cs1": 67.9, "cs2": 21.5, "cs3": 8.36, "cs4": 2.24}


def test_project_states_conserves_quantity() -> None:
    projected = forecast.project_states("bearing", 50.0, 30.0, 15.0, 5.0, 25)
    assert sum(projected.values()) == pytest.approx(100.0, abs=0.01)
    assert projected["cs4"] > 5.0
    assert projected["cs1"] < 50.0


def test_project_states_rejects_bad_years() -> None:
    with pytest.raises(ValidationError):
        forecast.project_states("deck", 1.0, 0.0, 0.0, 0.0, -1)
    with pytest.raises(ValidationError):
        forecast.project_states("deck", 1.0, 0.0, 0.0, 0.0, 101)


def test_element_and_bridge_forecast(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    result = forecast.element_forecast(store, element["id"], years=10)
    assert result["kind"] == "deck"
    assert result["cs4_pct"] > 2.0
    bridge_result = forecast.bridge_forecast(store, bridge["id"], years=10)
    assert bridge_result["elements"] == 1
    assert bridge_result["cs4"] == result["cs4"]


def test_years_until_severe(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    result = forecast.years_until_severe(store, element["id"], threshold_pct=10.0)
    assert result["years"] is not None
    assert result["cs4_pct"] >= 10.0
    before = forecast.element_forecast(store, element["id"], years=int(result["years"]) - 1)
    assert before["cs4_pct"] < 10.0


def test_intervention_window_escalation_forces_now() -> None:
    # No discounting: scope only grows, so year zero wins at
    # 100000 * (1 + 2 * 5/100) = 110000 cents.
    result = forecast.intervention_window(
        cs3=20.0,
        cs4=5.0,
        quantity=100.0,
        annual_rate=0.05,
        repair_cost_cents=100_000,
        escalation_per_severe_share=2.0,
        discount_pct=0.0,
        horizon_years=10,
    )
    assert result["best_year"] == 0
    assert result["best_cost_cents"] == 110_000
    assert result["saving_share"] == 0.0
    assert result["state"] == "intervene_now_escalation_outruns_discount"


def test_intervention_window_discount_defers() -> None:
    # No escalation at 10% discount: year five costs
    # 100000 / 1.1**5 = 62092 cents, severe reaches 9.52%.
    result = forecast.intervention_window(
        cs3=20.0,
        cs4=5.0,
        quantity=100.0,
        annual_rate=0.05,
        repair_cost_cents=100_000,
        escalation_per_severe_share=0.0,
        discount_pct=10.0,
        horizon_years=5,
    )
    assert result["best_year"] == 5
    assert result["best_cost_cents"] == 62_092
    assert result["severe_pct_at_best"] == 9.52
    assert result["state"] == "defer_beyond_horizon_still_cheaper"


def test_intervention_window_rejects_overfull_states() -> None:
    with pytest.raises(ValidationError):
        forecast.intervention_window(
            cs3=80.0,
            cs4=30.0,
            quantity=100.0,
            annual_rate=0.05,
            repair_cost_cents=100_000,
            escalation_per_severe_share=1.0,
            discount_pct=3.0,
            horizon_years=5,
        )


def test_due_bridges_never_inspected_first(store: Store) -> None:
    first = make_bridge(store, code="BR-001")
    make_bridge(store, code="BR-002")
    inspection = inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=first["id"],
        kind="routine",
        inspector="ivy",
        scheduled_on="2024-01-10",
        due_on="2024-02-10",
    )
    inspections.complete_inspection(
        store,
        actor=ACTOR,
        inspection_id=inspection["id"],
        completed_on="2024-01-20",
        condition=7,
    )
    due = programme.due_bridges(store, kind="routine", as_of="2025-01-01")
    assert [row["bridge_code"] for row in due] == ["BR-002"]
    assert due[0]["never_inspected"] is True
    due_later = programme.due_bridges(store, kind="routine", as_of="2026-02-01")
    assert [row["bridge_code"] for row in due_later] == ["BR-002", "BR-001"]


def test_schedule_programme_creates_for_due_only(store: Store) -> None:
    make_bridge(store, code="BR-001")
    make_bridge(store, code="BR-002")
    result = programme.schedule_programme(
        store,
        actor=ACTOR,
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-03-01",
        due_on="2026-04-01",
    )
    assert result["scheduled"] == 2
    assert result["bridge_codes"] == ["BR-001", "BR-002"]
    again = programme.schedule_programme(
        store,
        actor=ACTOR,
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-03-01",
        due_on="2026-04-01",
    )
    assert again["scheduled"] == 0
    assert len(inspections.list_inspections(store)) == 2


def test_condition_index_outlook_crosses_floor() -> None:
    # Index now: (70*100 + 20*75 + 8*40) / 100 = 88.2. One deck
    # year at 3% gives 67.9/21.5/8.36/2.24, index 87.369, so a
    # floor of 88 is crossed in year one, decay 0.831 points.
    result = forecast.condition_index_outlook(
        cs1=70.0,
        cs2=20.0,
        cs3=8.0,
        cs4=2.0,
        annual_rate=0.03,
        floor_index=88.0,
        horizon_years=1,
    )
    assert result == {
        "index_now": 88.2,
        "index_at_horizon": 87.37,
        "decay_points_per_year": 0.831,
        "years_until_floor": 1,
        "state": "crosses_floor_within_horizon",
    }


def test_condition_index_outlook_holds_and_rejects_empty() -> None:
    result = forecast.condition_index_outlook(
        cs1=100.0,
        cs2=0.0,
        cs3=0.0,
        cs4=0.0,
        annual_rate=0.0,
        floor_index=50.0,
        horizon_years=10,
    )
    assert result["index_at_horizon"] == 100.0
    assert result["years_until_floor"] is None
    assert result["state"] == "holds_above_floor"
    with pytest.raises(ValidationError):
        forecast.condition_index_outlook(
            cs1=0.0,
            cs2=0.0,
            cs3=0.0,
            cs4=0.0,
            annual_rate=0.03,
            floor_index=50.0,
            horizon_years=10,
        )


def test_treatment_effect_resets_mid_states() -> None:
    # No drift, full treatment in year one: cs2 and cs3
    # reset to cs1, lifting the index from 80.5 to 100.
    result = forecast.treatment_effect(
        cs1=50.0,
        cs2=30.0,
        cs3=20.0,
        cs4=0.0,
        annual_rate=0.0,
        treatment_year=1,
        treated_share=1.0,
        horizon_years=10,
    )
    assert result["index_without_treatment"] == 80.5
    assert result["index_with_treatment"] == 100.0
    assert result["condition_points_bought"] == 19.5
    assert result["state"] == "treatment_buys_substantial_condition"


def test_inspector_capacity_counts_report_days() -> None:
    # Two inspectors, ten weeks, two field inspections a
    # week each carrying 1.5 report days: capacity is 25
    # inspections against 40 due.
    result = programme.inspector_capacity(
        bridges_due=40,
        inspectors_available=2,
        inspections_per_inspector_week=2.0,
        weeks_available=10.0,
        report_days_per_inspection=1.5,
        working_days_per_week=5.0,
    )
    assert result["capacity_inspections"] == 25.0
    assert result["shortfall_inspections"] == 15.0
    assert result["inspector_weeks_needed"] == 32.0
    assert result["state"] == "due_list_exceeds_inspector_capacity"


def test_forecast_skill_systematically_optimistic() -> None:
    result = forecast.forecast_skill(
        forecasts_made=40,
        forecasts_within_tolerance=18,
        mean_error_points=4.5,
        mean_absolute_error_points=5.0,
        horizon_years=10.0,
    )
    assert result["within_tolerance_share"] == 0.45
    assert result["bias_ratio"] == 0.9
    assert result["state"] == "forecasts_systematically_optimistic"


def test_inspector_succession_retirement_cliff() -> None:
    result = programme.inspector_succession(
        inspectors_total=20,
        inspectors_over_sixty=10,
        inspectors_under_five_years_experience=4,
        bridges_per_inspector=40.0,
        training_pipeline_per_year=1,
    )
    assert result["over_sixty_share"] == 0.5
    assert result["replacement_years"] == 10.0
    assert result["state"] == "retirement_cliff_without_pipeline"


def test_forecast_horizon_unfunded() -> None:
    result = forecast.forecast_horizon_honesty(
        horizon_years=30.0,
        inspection_interval_years=6.0,
        deterioration_rate_uncertainty_share=0.2,
        treatments_assumed=10,
        treatments_funded_share=0.2,
    )
    assert result["inspection_intervals_spanned"] == 5.0
    assert result["state"] == "forecast_assumes_unfunded_treatments"


def test_inspection_seasonality_crunch() -> None:
    from spanmark import programme

    result = programme.inspection_seasonality(
        inspections_by_quarter_peak_share=0.55,
        weather_lost_days_per_year=12.0,
        daylight_limited_months=3,
        backlog_cleared_in_summer_share=0.6,
        overtime_hours_share=0.25,
    )
    assert result["peak_quarter_share"] == 0.55
    assert result["state"] == "summer_crunch_staffed_by_overtime"


def test_severe_share_uncertainty_at_the_threshold() -> None:
    # From 10% severe with 10% of the remainder entering
    # each year, two years give 1 - 0.9 * 0.81 = 27.1%.
    # A threshold at the expectation is a coin toss.
    result = forecast.severe_share_uncertainty(
        initial_severe_share=0.1,
        annual_entry_share=0.1,
        years=2,
        effective_elements=100,
        rate_uncertainty_share=0.0,
        threshold_share=0.271,
    )
    assert result["expected_severe_share"] == 0.271
    assert result["sampling_std_share"] == 0.0444
    assert result["probability_over_threshold_share"] == 0.5
    assert result["state"] == "severe_share_more_likely_than_not_over_threshold"


def test_forecast_calibration_gap_beyond_binomial_weather() -> None:
    # Predicted 20%, observed 30% over 100 outcomes: the
    # binomial spread is 4 points, so the gap is 2.5
    # standard deviations, not luck.
    result = forecast.forecast_calibration(
        predicted_event_share=0.2,
        observed_event_share=0.3,
        sample_count=100,
        tolerance_share=0.05,
    )
    assert result["calibration_error_share"] == 0.1
    assert result["binomial_std_share"] == 0.04
    assert result["calibration_z"] == 2.5
    assert result["brier_score"] == 0.22
    assert result["state"] == "forecast_probabilities_miscalibrated"


def test_inspection_backlog_clears_at_net_rate() -> None:
    # 120 backlogged, net clearance 15 a month: eight
    # months to clear, nothing left at a year.
    result = programme.inspection_backlog_clearance(
        backlog_count=120,
        arrivals_per_month=10.0,
        completions_per_month=25.0,
        horizon_months=12,
    )
    assert result["net_clearance_per_month"] == 15.0
    assert result["months_to_clear"] == 8.0
    assert result["backlog_at_horizon"] == 0.0
    assert result["state"] == "backlog_clears_inside_horizon"


def test_access_window_capacity_after_setup() -> None:
    # Ten 8-hour windows less 2 hours setup leave 60
    # usable hours; at 1.5 hours each, exactly 40
    # inspections fit.
    result = programme.access_window_capacity(
        required_inspections=40,
        windows_per_year=10,
        hours_per_window=8.0,
        setup_hours_per_window=2.0,
        hours_per_inspection=1.5,
    )
    assert result["usable_hours"] == 60.0
    assert result["inspection_capacity"] == 40
    assert result["state"] == "windows_exactly_full_no_slack"


def test_deterioration_half_life_proportional() -> None:
    # Losing 10% a year from 80: halving to the 40 floor
    # takes ln(0.5)/ln(0.9) = 6.5788 years.
    result = forecast.deterioration_half_life(
        annual_loss_share=0.1,
        current_index=80.0,
        floor_index=40.0,
        inspection_interval_years=6.0,
    )
    assert result["half_life_years"] == 6.5788
    assert result["years_to_floor"] == 6.5788
    assert result["state"] == "deterioration_pace_visible_to_inspections"


def test_ensemble_spread_adds_in_quadrature() -> None:
    # Between 3 and within 4 give total std 5; threshold
    # 60 is two sigmas under the mean of 70.
    result = forecast.ensemble_forecast_spread(
        model_count=5,
        mean_index=70.0,
        between_model_std=3.0,
        within_model_std=4.0,
        threshold_index=60.0,
    )
    assert result["total_std"] == 5.0
    assert result["probability_below_threshold_share"] == 0.0228
    assert result["state"] == "ensemble_forecast_above_threshold"


def test_inspector_utilisation_queue_factor() -> None:
    # Ten inspectors at 100 a year less 10% absence give
    # 900 capacity; demand 720 is 80% utilisation and a
    # queue factor of four.
    result = programme.inspector_utilisation_queue(
        inspectors=10,
        inspections_per_inspector_year=100.0,
        demand_per_year=720.0,
        absence_share=0.1,
    )
    assert result["effective_capacity_per_year"] == 900.0
    assert result["utilisation_share"] == 0.8
    assert result["queue_factor"] == 4.0
    assert result["state"] == "utilisation_leaves_little_slack"


def test_report_review_turnaround_weeks() -> None:
    # Three reviewers at 16 hours, 4 hours a report:
    # capacity 12 a week against 10 arrivals clears 60
    # pending in 30 weeks.
    result = programme.report_review_turnaround(
        reports_pending=60,
        arrivals_per_week=10.0,
        reviewers=3,
        review_hours_each=4.0,
        hours_per_week_each=16.0,
    )
    assert result["review_capacity_per_week"] == 12.0
    assert result["weeks_to_clear"] == 30.0
    assert result["state"] == "review_backlog_beyond_a_quarter"


def test_weibull_exponential_special_case() -> None:
    # Shape 1 is exponential: over one scale life from
    # birth, failure chance is 1 - e^-1 = 63.21%.
    result = forecast.weibull_failure_forecast(
        shape=1.0,
        scale_years=50.0,
        age_years=0.0,
        horizon_years=50.0,
    )
    assert result["conditional_failure_share"] == 0.6321
    assert result["median_life_years"] == 34.66
    assert result["state"] == "more_likely_to_fail_than_survive_horizon"


def test_prediction_interval_overconfident() -> None:
    # 80 covered of 100 at nominal 90%: binomial std is
    # 3 points, so the gap is over three sigmas.
    result = forecast.prediction_interval_coverage(
        intervals_issued=100,
        outcomes_covered=80,
        nominal_coverage_share=0.9,
    )
    assert result["coverage_share"] == 0.8
    assert result["coverage_z"] == -3.3333
    assert result["state"] == "intervals_overconfident_cover_too_rarely"


def test_training_pipeline_graduates() -> None:
    result = programme.training_competency_pipeline(
        trainees=20,
        months_to_competent=12.0,
        attrition_share=0.1,
        mentors=5,
        trainees_per_mentor_cap=5.0,
    )
    assert result["expected_graduates"] == 18.0
    assert result["trainees_per_mentor"] == 4.0
    assert result["state"] == "training_pipeline_delivers"


def test_equipment_calibration_backlog() -> None:
    # 120 instruments on a 12-month interval need 10 a
    # month; lab capacity 15 clears 24 overdue in 4.8.
    result = programme.equipment_calibration_due(
        instruments=120,
        calibration_interval_months=12.0,
        overdue_count=24,
        lab_capacity_per_month=15.0,
    )
    assert result["due_per_month"] == 10.0
    assert result["months_to_clear"] == 4.8
    assert result["state"] == "fifth_of_fleet_overdue"


def test_brier_skill_score() -> None:
    # Brier 0.12 against climatology 0.20: skill 0.4.
    result = forecast.brier_skill_score(
        brier_score=0.12,
        climatology_brier=0.2,
        cases=100,
    )
    assert result["skill_score"] == 0.4
    assert result["state"] == "skill_strong_over_climatology"


def test_ensemble_model_weights() -> None:
    # RMSE 2 against 4: inverse-variance weights
    # 0.8/0.2, combined RMSE 1.7889.
    result = forecast.ensemble_model_weights(first_rmse=2.0, second_rmse=4.0)
    assert result["first_weight_share"] == 0.8
    assert result["combined_rmse"] == 1.7889
    assert result["state"] == "blend_improves_on_both_models"


def test_overtime_effective_hours() -> None:
    # 40 base plus 10 overtime at 75% productivity and
    # 50% premium: 47.5 effective, 55 paid units.
    result = programme.overtime_effective_hours(
        base_hours=40.0,
        overtime_hours=10.0,
        overtime_premium_share=0.5,
        overtime_productivity_share=0.75,
    )
    assert result["effective_hours"] == 47.5
    assert result["paid_hour_units"] == 55.0
    assert result["state"] == "overtime_exchange_acceptable"


def test_shift_coverage_staffing() -> None:
    # Two posts around the clock on 12-hour shifts with
    # 15% relief need 6.44 FTE.
    result = programme.shift_coverage_staffing(
        posts=2,
        hours_per_day=24.0,
        days_per_week=7,
        shift_hours=12.0,
        relief_share=0.15,
    )
    assert result["weekly_post_hours"] == 336.0
    assert result["required_fte"] == 6.44
    assert result["state"] == "coverage_staffing_workable"


def test_forecast_bias_correction() -> None:
    # Bias 3 inside RMSE 5 corrects to RMSE 4.
    result = forecast.forecast_bias_correction(
        mean_error=3.0,
        rmse=5.0,
        cases=100,
    )
    assert result["corrected_rmse"] == 4.0
    assert result["bias_share_of_rmse"] == 0.6
    assert result["state"] == "bias_material_share_of_error"


def test_damped_trend_forecast() -> None:
    # Level 70 falling 2 a year at damping 0.8 over
    # five years lands at 64.62, not 60.
    result = forecast.damped_trend_forecast(
        level=70.0,
        trend_per_year=-2.0,
        damping_share=0.8,
        years=5,
    )
    assert result["forecast_level"] == 64.62
    assert result["undamped_level"] == 60.0
    assert result["state"] == "damped_forecast_workable"


def test_absenteeism_cover() -> None:
    # Twenty staff at 10% absence expect eighteen
    # available against a minimum of sixteen.
    result = programme.absenteeism_cover(
        staff=20,
        absence_share=0.1,
        minimum_staff=16,
    )
    assert result["expected_available"] == 18.0
    assert result["required_headcount"] == 18
    assert result["state"] == "cover_adequate"


def test_meeting_load_cost() -> None:
    # Eight people, two hours, forty weeks: 640
    # person-hours.
    result = programme.meeting_load_cost(
        people=8,
        hours_per_week=2.0,
        weeks=40,
        hourly_cost_cents=5000,
    )
    assert result["person_hours"] == 640.0
    assert result["total_cost_cents"] == 3_200_000
    assert result["state"] == "meeting_load_workable"


def test_ar1_forecast() -> None:
    # Last 80 against mean 70 at persistence 0.8 two
    # steps out: 76.4.
    result = forecast.ar1_forecast(
        last_value=80.0,
        mean_value=70.0,
        persistence_share=0.8,
        steps=2,
        innovation_std=3.0,
    )
    assert result["forecast_value"] == 76.4
    assert result["state"] == "mean_reversion_under_way"


def test_pinball_loss() -> None:
    # P90 forecast 90 beaten by actual 100: loss 9.
    result = forecast.pinball_loss(
        quantile_share=0.9,
        actual=100.0,
        forecast=90.0,
    )
    assert result["pinball_loss"] == 9.0
    assert result["state"] == "actual_beat_high_quantile_forecast"


def test_span_of_control_layers() -> None:
    # A hundred staff at span seven: three layers,
    # fifteen plus three plus one managers.
    result = programme.span_of_control_layers(staff=100, span=7)
    assert result["layers"] == 3
    assert result["managers_estimate"] == 19
    assert result["state"] == "structure_proportionate"


def test_onboarding_ramp_cost() -> None:
    # Four hires ramping over twelve weeks from half
    # productivity lose 480 hours.
    result = programme.onboarding_ramp_cost(
        new_hires=4,
        weeks_to_full=12,
        starting_productivity_share=0.5,
        hours_per_week=40.0,
        hourly_cost_cents=5000,
    )
    assert result["lost_hours"] == 480.0
    assert result["lost_cost_cents"] == 2_400_000
    assert result["state"] == "ramp_cost_workable"


def test_forecast_value_added() -> None:
    result = forecast.forecast_value_added(
        naive_rmse=10.0,
        model_rmse=8.0,
        cases=100,
    )
    assert result["improvement_share"] == 0.2
    assert result["state"] == "value_added_useful"


def test_prediction_interval_width() -> None:
    # Std five at z 1.96 gives width 19.6 against a
    # decision gap of ten.
    result = forecast.prediction_interval_width(
        forecast_std=5.0,
        z_multiplier=1.96,
        decision_threshold_gap=10.0,
    )
    assert result["interval_width"] == 19.6
    assert result["state"] == "interval_wider_than_decision_gap"


def test_workload_levelling() -> None:
    # Four hundred work-weeks over twenty weeks
    # averages twenty staff against a peak of thirty.
    result = programme.workload_levelling(
        total_work_weeks=400.0,
        weeks=20,
        peak_demand_staff=30,
        available_staff=25,
    )
    assert result["average_staff"] == 20.0
    assert result["peak_to_average_ratio"] == 1.5
    assert result["state"] == "peak_demand_exceeds_available_staff"


def test_handover_risk() -> None:
    result = programme.handover_risk(
        key_people=5,
        documented_share=0.4,
        notice_weeks=4,
        handover_weeks_needed=8,
    )
    assert result["handover_shortfall_weeks"] == 4
    assert result["state"] == "notice_shorter_than_handover_needs"


def test_forecast_horizon_limit() -> None:
    # Skill 0.9 decaying 5% a step crosses 0.45
    # after about 13.5 steps.
    result = forecast.forecast_horizon_limit(
        initial_skill=0.9,
        decay_share_per_step=0.05,
        minimum_skill=0.45,
    )
    assert result["useful_steps"] == 13.5134
    assert result["state"] == "useful_horizon_stated"


def test_ensemble_diversity() -> None:
    # Four members at 0.5 correlation: 1.6 effective.
    result = forecast.ensemble_diversity(
        members=4,
        mean_pairwise_correlation=0.5,
    )
    assert result["effective_members"] == 1.6
    assert result["state"] == "ensemble_diversity_real"


def test_succession_coverage() -> None:
    result = programme.succession_coverage(
        critical_roles=20,
        roles_with_successor=15,
        ready_now_share=0.6,
    )
    assert result["coverage_share"] == 0.75
    assert result["ready_now_roles"] == 9
    assert result["state"] == "succession_coverage_workable"


def test_escalation_path() -> None:
    result = programme.escalation_path(
        levels=4,
        days_per_level=3.0,
        decision_deadline_days=10,
    )
    assert result["total_latency_days"] == 12.0
    assert result["state"] == "escalation_exceeds_deadline"


def test_forecast_revision() -> None:
    result = forecast.forecast_revision(
        previous_forecast=100.0,
        revised_forecast=110.0,
        actual=115.0,
    )
    assert result["error_before"] == 15.0
    assert result["error_after"] == 5.0
    assert result["state"] == "revision_improved_forecast"


def test_forecast_anchoring() -> None:
    # Forecast 0.6 against base 0.2 on weak evidence.
    result = forecast.forecast_anchoring(
        forecast=0.6,
        base_rate=0.2,
        evidence_strength_share=0.3,
    )
    assert result["distance_from_base"] == 0.4
    assert result["state"] == "far_from_base_on_weak_evidence"


def test_decision_latency_cost() -> None:
    result = programme.decision_latency_cost(
        decisions_waiting=10,
        average_wait_days=20.0,
        daily_delay_cost_cents=50_000,
    )
    assert result["total_delay_cost_cents"] == 10_000_000
    assert result["state"] == "decision_latency_workable"


def test_rework_rate() -> None:
    result = programme.rework_rate(
        work_packages=40,
        packages_reworked=10,
        rework_cost_share=0.3,
    )
    assert result["rework_share"] == 0.25
    assert result["state"] == "quarter_of_work_reworked"


def test_forecast_skill_score() -> None:
    # Model RMSE eight against reference ten:
    # skill one minus 0.64.
    result = forecast.forecast_skill_score(
        model_rmse=8.0,
        reference_rmse=10.0,
    )
    assert result["skill_score"] == 0.36
    assert result["state"] == "skill_material"


def test_quantile_crossing_check() -> None:
    result = forecast.quantile_crossing_check(
        lower_quantile=90.0,
        median=100.0,
        upper_quantile=130.0,
    )
    assert result["interval_width"] == 40.0
    assert result["upper_share_of_width"] == 0.75
    assert result["state"] == "upper_tail_dominant"


def test_scope_freeze_breaches() -> None:
    result = programme.scope_freeze_breaches(
        changes_after_freeze=12,
        freeze_months=6,
        scope_items=100,
    )
    assert result["breaches_per_month"] == 2.0
    assert result["state"] == "freeze_holding"


def test_benefits_realisation() -> None:
    result = programme.benefits_realisation(
        promised_benefit_cents=50_000_000,
        realised_benefit_cents=10_000_000,
        years_since_delivery=2.0,
        benefit_horizon_years=4.0,
    )
    assert result["realised_share"] == 0.2
    assert result["state"] == "benefits_far_behind_promise"


def test_forecast_dispersion() -> None:
    result = forecast.forecast_dispersion(
        member_forecasts_std=3.0,
        outcome_std=10.0,
    )
    assert result["spread_ratio"] == 0.3
    assert result["state"] == "ensemble_under_dispersive"


def test_lead_time_skill() -> None:
    result = forecast.lead_time_skill(
        skill_at_lead=0.3,
        skill_at_short_lead=0.8,
        lead_steps=12,
    )
    assert result["retention_share"] == 0.375
    assert result["state"] == "half_skill_lost_by_lead_time"


def test_stakeholder_alignment() -> None:
    result = programme.stakeholder_alignment(
        stakeholders=20,
        aligned=14,
        blocking=2,
    )
    assert result["aligned_share"] == 0.7
    assert result["state"] == "alignment_workable"


def test_assurance_findings() -> None:
    result = programme.assurance_findings(
        findings_total=40,
        findings_closed=15,
        overdue_findings=12,
    )
    assert result["open_findings"] == 25
    assert result["state"] == "overdue_findings_piling_up"


def test_forecast_update_frequency() -> None:
    result = forecast.forecast_update_frequency(
        updates_per_year=2,
        decision_cycle_months=3,
        data_lag_days=30,
    )
    assert result["update_interval_months"] == 6.0
    assert result["state"] == "forecasts_slower_than_decisions"


def test_scenario_coverage() -> None:
    result = forecast.scenario_coverage(
        scenarios_run=12,
        plausible_scenarios=40,
        tail_scenarios=3,
    )
    assert result["coverage_share"] == 0.3
    assert result["state"] == "scenario_coverage_workable"


def test_gateway_readiness() -> None:
    result = programme.gateway_readiness(
        criteria_total=20,
        criteria_met=18,
        critical_criteria_unmet=1,
    )
    assert result["met_share"] == 0.9
    assert result["state"] == "critical_criteria_unmet"


def test_dependency_health() -> None:
    result = programme.dependency_health(
        dependencies=40,
        dependencies_late=12,
        dependencies_without_owner=2,
    )
    assert result["late_share"] == 0.3
    assert result["state"] == "quarter_of_dependencies_late"


def test_forecast_horizon_value() -> None:
    result = forecast.forecast_horizon_value(
        decisions_per_year=4,
        forecast_horizon_months=6,
        decision_lead_months=12,
    )
    assert result["coverage_multiple"] == 0.5
    assert result["state"] == "horizon_shorter_than_decision_lead"


def test_prediction_market_calibration() -> None:
    result = forecast.prediction_market_calibration(
        forecast_probability_share=0.8,
        outcome_frequency_share=0.5,
        forecasts_made=100,
    )
    assert result["calibration_gap"] == 0.3
    assert result["state"] == "probabilities_badly_calibrated"


def test_mobilisation_curve() -> None:
    result = programme.mobilisation_curve(
        peak_workforce=120,
        weeks_to_peak=30,
        total_weeks=52,
    )
    assert result["plateau_weeks"] == 22
    assert result["state"] == "half_programme_spent_mobilising"


def test_demobilisation_tail() -> None:
    result = programme.demobilisation_tail(
        tail_weeks=8,
        total_weeks=52,
        tail_cost_cents=4_000_000,
    )
    assert result["weekly_tail_cost_cents"] == 500_000
    assert result["state"] == "noticeable_demobilisation_tail"


def test_trend_extrapolation_risk() -> None:
    result = forecast.trend_extrapolation_risk(
        observed_years=5,
        extrapolated_years=15,
        annual_change_share=0.1,
    )
    assert result["extrapolation_ratio"] == 3.0
    assert result["state"] == "extrapolating_twice_the_evidence"


def test_base_rate_forecast() -> None:
    result = forecast.base_rate_forecast(
        base_rate_share=0.2,
        case_specific_share=0.8,
        weight_on_case_share=0.5,
    )
    assert result["blended_share"] == 0.5
    assert result["state"] == "base_rate_respected"


def test_shift_pattern_fatigue() -> None:
    result = programme.shift_pattern_fatigue(
        shift_hours=12.0,
        consecutive_shifts=7,
        rest_days_between_blocks=2,
    )
    assert result["exposure_hours"] == 84.0
    assert result["state"] == "fatigue_exposure_high"


def test_night_work_share() -> None:
    result = programme.night_work_share(
        night_hours=300.0,
        total_hours=1000.0,
        night_premium_share=0.5,
    )
    assert result["night_share"] == 0.3
    assert result["cost_uplift_share"] == 0.15
    assert result["state"] == "quarter_work_at_night"


def test_forecast_update_value() -> None:
    result = forecast.forecast_update_value(
        error_before=100.0,
        error_after=70.0,
        updates_per_year=12,
    )
    assert result["error_reduction_share"] == 0.3
    assert result["state"] == "updates_improve_forecast"


def test_climatology_skill() -> None:
    result = forecast.climatology_skill(
        forecast_error=90.0,
        climatology_error=100.0,
    )
    assert result["error_ratio"] == 0.9
    assert result["state"] == "barely_beats_climatology"


def test_toolbox_talk_coverage() -> None:
    result = programme.toolbox_talk_coverage(
        talks_held=40,
        talks_planned=52,
        attendance_share=0.9,
    )
    assert result["delivery_share"] == 0.7692
    assert result["state"] == "toolbox_talks_missing"


def test_near_miss_reporting() -> None:
    result = programme.near_miss_reporting(
        near_misses=120,
        incidents=10,
        workforce=200,
    )
    assert result["misses_per_incident"] == 12.0
    assert result["state"] == "near_miss_culture_healthy"


def test_years_until_severe_beyond_horizon(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    result = forecast.years_until_severe(store, element["id"], threshold_pct=99.0)
    assert result["state"] == "severe_threshold_beyond_horizon"


def test_forecast_degenerate_inputs() -> None:
    certain = forecast.severe_share_uncertainty(
        initial_severe_share=1.0,
        annual_entry_share=0.0,
        years=10,
        effective_elements=100,
        rate_uncertainty_share=0.1,
        threshold_share=0.5,
    )
    assert certain["expected_severe_share"] == 1.0
    assert certain["probability_over_threshold_share"] == 1.0
    still = forecast.deterioration_half_life(
        annual_loss_share=0.0, current_index=80.0, floor_index=40.0, inspection_interval_years=6.0
    )
    assert still["half_life_years"] is None
    assert still["state"] == "no_proportional_deterioration_to_project"
    agreed = forecast.ensemble_forecast_spread(
        model_count=5,
        mean_index=60.0,
        between_model_std=0.0,
        within_model_std=0.0,
        threshold_index=70.0,
    )
    assert agreed["total_std"] == 0.0
    assert agreed["probability_below_threshold_share"] == 1.0
    undamped = forecast.damped_trend_forecast(
        level=80.0, trend_per_year=-2.0, damping_share=1.0, years=10
    )
    assert undamped["trend_factor"] == 10.0
    assert undamped["forecast_level"] == 60.0
    assert undamped["state"] == "almost_no_damping_trend_runs_straight"
