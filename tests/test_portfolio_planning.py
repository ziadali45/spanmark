from __future__ import annotations

import pytest

from spanmark import bridges, budgets, closures, planning, portfolio
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def _second_bridge(store: Store) -> dict:
    return bridges.create_bridge(
        store,
        actor=ACTOR,
        code="BR-002",
        name="Old Arch",
        route="R9",
        crossing="Creek",
        year_built=1930,
        length_m=40.0,
        width_m=7.0,
        lanes=1,
        owner="Town",
    )


def test_portfolio_slices(store: Store) -> None:
    first = make_bridge(store)
    second = _second_bridge(store)
    make_span(store, first["id"])
    owners = portfolio.by_owner(store)
    assert {row["owner"] for row in owners} == {"County", "Town"}
    routes = portfolio.by_route(store)
    assert routes[0]["route"] == "R9"
    assert routes[0]["bridges"] == 2
    assert routes[0]["total_length_m"] == 160.0
    ages = portfolio.age_bands(store, as_of="2026-01-01")
    bands = {row["band"] for row in ages}
    assert bands == {"25_to_49", "75_plus"}
    materials = portfolio.by_material(store)
    assert materials[0]["material"] == "steel"
    assert portfolio.oldest_bridges(store)[0]["code"] == "BR-002"
    assert portfolio.longest_bridges(store)[0]["code"] == "BR-001"
    assert second["year_built"] == 1930


def test_budget_burn_ratio(store: Store) -> None:
    budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="inspection",
        allocated_cents=1_000_000,
    )
    rows = planning.budget_burn(store, fiscal_year=2026, as_of="2026-07-02")
    # Day 183 of 365 is 50.14% elapsed; nothing spent, burn 0.
    assert rows[0]["elapsed_pct"] == 50.14
    assert rows[0]["burn_ratio"] == 0.0
    assert rows[0]["over_pace"] is False
    with pytest.raises(ValidationError):
        planning.budget_burn(store, fiscal_year=2026, as_of="2027-01-01")


def test_closure_calendar_and_route_days(store: Store) -> None:
    bridge = make_bridge(store)
    closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="lane",
        starts_on="2026-04-01",
        ends_on="2026-04-10",
        reason="Survey",
    )
    calendar = planning.closure_calendar(store, starts_on="2026-04-05", ends_on="2026-04-30")
    assert len(calendar) == 1
    assert calendar[0]["days"] == 10
    route_days = planning.route_closure_days(store, starts_on="2026-04-05", ends_on="2026-04-30")
    # Clipped to the window: Apr 5..10 inclusive is 6 days.
    assert route_days[0]["closure_days"] == 6
    assert planning.closure_calendar(store, starts_on="2026-05-01", ends_on="2026-05-31") == []


def test_due_digest_empty_network(store: Store) -> None:
    make_bridge(store)
    digest = planning.due_digest(store, as_of="2026-03-01", horizon_days=90)
    assert digest["attention_count"] == 0
    assert digest["overdue_inspections"] == []
    with pytest.raises(ValidationError):
        planning.due_digest(store, as_of="2026-03-01", horizon_days=9999)


def test_replacement_wave_groups_cohorts_by_decade(store: Store) -> None:
    make_bridge(store)  # 1985, 120 m x 11 m, 2 lanes: ends 2085
    _second_bridge(store)  # 1930, 40 m x 7 m, 1 lane: ends 2030
    bridges.create_bridge(
        store,
        actor=ACTOR,
        code="BR-003",
        name="Mid Century",
        route="R9",
        crossing="Mill Stream",
        year_built=1955,
        length_m=60.0,
        width_m=9.0,
        lanes=2,
        owner="County",
    )
    wave = portfolio.replacement_wave(store, as_of="2026-01-01", horizon_years=30)
    assert wave["already_past_planning_life"]["bridges"] == 0
    assert wave["beyond_horizon"] == 1
    assert wave["wave"] == [
        {
            "decade": 2030,
            "bridges": 1,
            "deck_area_m2": 280.0,
            "lane_km": 0.04,
            "state": "wave_bucket_populated",
        },
        {
            "decade": 2050,
            "bridges": 1,
            "deck_area_m2": 540.0,
            "lane_km": 0.12,
            "state": "wave_bucket_populated",
        },
    ]
    assert wave["peak_decade"] == 2050
    with pytest.raises(ValidationError):
        portfolio.replacement_wave(store, as_of="2026-01-01", horizon_years=0)


def test_deck_area_by_status(store: Store) -> None:
    make_bridge(store)
    rows = portfolio.deck_area_by_status(store)
    assert len(rows) == 1
    assert rows[0]["bridges"] == 1
    assert rows[0]["deck_area_m2"] == 1320.0
    assert rows[0]["lane_km"] == 0.24


def test_spend_projection_on_pace() -> None:
    # Half the money at half the year projects to the full
    # allocation; 500000 uncommitted over six months.
    result = planning.spend_projection(
        allocated_cents=1_200_000,
        spent_cents=600_000,
        committed_cents=100_000,
        elapsed_pct=50.0,
    )
    assert result["projected_year_end_cents"] == 1_200_000
    assert result["uncommitted_cents"] == 500_000
    assert result["monthly_allowance_cents"] == 83_333
    assert result["state"] == "spending_on_pace_for_allocation"


def test_spend_projection_overspend() -> None:
    result = planning.spend_projection(
        allocated_cents=1_200_000,
        spent_cents=900_000,
        committed_cents=0,
        elapsed_pct=50.0,
    )
    assert result["projected_year_end_cents"] == 1_800_000
    assert result["state"] == "overspend_projected_at_current_pace"


def test_programme_smoothness_spike_over_budget() -> None:
    # A 500M peak in a 1000M ten-year programme is five
    # times the mean year and 200M over the annual budget.
    result = planning.programme_smoothness(
        peak_year_cents=500_000_000,
        total_programme_cents=1_000_000_000,
        programme_years=10,
        annual_budget_cents=300_000_000,
    )
    assert result["mean_year_cents"] == 100_000_000
    assert result["spike_ratio"] == 5.0
    assert result["excess_over_budget_cents"] == 200_000_000
    assert result["state"] == "peak_year_exceeds_annual_budget"


def test_age_profile_old_tail() -> None:
    # Mean 55 against median 40: a fifteen-year skew, with
    # a third of the stock over sixty.
    result = portfolio.age_profile(
        mean_age_years=55.0,
        median_age_years=40.0,
        share_over_sixty_years=0.33,
        share_under_twenty_years=0.1,
        planning_life_years=100.0,
    )
    assert result["skew_years"] == 15.0
    assert result["mean_life_spent_share"] == 0.55
    assert result["state"] == "old_tail_pulls_the_average"


def test_calendar_collision_detour_closed() -> None:
    result = planning.calendar_collision(
        closures_planned=14,
        overlapping_pairs=3,
        same_route_overlaps=0,
        detour_route_closures=1,
        window_days=28,
    )
    assert result["closures_per_week"] == 3.5
    assert result["state"] == "detour_route_itself_closed_reschedule"


def test_owner_concentration_dominant_owner_lags() -> None:
    result = portfolio.owner_concentration(
        largest_owner_share=0.7,
        owners_total=8,
        bridges_without_owner_share=0.01,
        largest_owner_mean_health=60.0,
        network_mean_health=72.0,
    )
    assert result["health_gap_points"] == -12.0
    assert result["state"] == "dominant_owner_lags_network"


def test_programme_credibility_unfunded_years() -> None:
    result = planning.programme_credibility(
        programme_years=5,
        years_funded_share=0.4,
        projects_with_design_share=0.7,
        projects_slipped_last_year_share=0.2,
        contingency_share=0.1,
    )
    assert result["programme_years"] == 5
    assert result["state"] == "later_years_unfunded_wish_not_plan"


def test_plan_dependency_risk_long_chain() -> None:
    result = planning.plan_dependency_risk(
        projects_total=20,
        projects_with_predecessors=12,
        longest_dependency_chain=6,
        critical_path_slack_days=10.0,
        shared_resource_projects=4,
    )
    assert result["dependent_share"] == 0.6
    assert result["state"] == "long_chain_no_slack_one_slip_moves_all"


def test_portfolio_diversity_lockstep() -> None:
    result = portfolio.portfolio_diversity(
        structure_types=3,
        largest_type_share=0.85,
        materials=2,
        largest_material_share=0.9,
        median_age_years=55.0,
    )
    assert result["structure_types"] == 3
    assert result["state"] == "one_type_one_material_lockstep_stock"


def test_budget_rephasing_reprices_the_deferred_balance() -> None:
    # 1,000,000 under a 400,000 cap at 10% repricing:
    # year 1 leaves 660,000, year 2 leaves 286,000, and
    # year 3 clears it for 1,086,000 in total.
    result = planning.budget_rephasing_plan(
        total_work_cents=1_000_000,
        annual_cap_cents=400_000,
        inflation_pct=10.0,
        deferral_penalty_pct=0.0,
        horizon_years=5,
        protected_share=0.2,
    )
    assert result["protected_cents"] == 200_000
    assert result["completion_year"] == 3
    assert result["total_spend_cents"] == 1_086_000
    assert result["deferral_extra_cents"] == 86_000
    assert [row["spend_cents"] for row in result["years"]] == [400_000, 400_000, 286_000]
    assert result["state"] == "rephasing_completes_within_horizon"


def test_budget_rephasing_protected_work_can_break_the_cap() -> None:
    result = planning.budget_rephasing_plan(
        total_work_cents=1_000_000,
        annual_cap_cents=400_000,
        inflation_pct=0.0,
        deferral_penalty_pct=0.0,
        horizon_years=5,
        protected_share=0.5,
    )
    assert result["protected_cents"] == 500_000
    assert result["state"] == "protected_work_exceeds_first_year_cap"


def test_crew_waterfill_priority_first_then_overtime() -> None:
    # Capacity 100 covers priority 60 and 40 of standard
    # 80; overtime cap 20 leaves 20 hours uncovered.
    result = planning.crew_allocation_waterfill(
        priority_demand_hours=60.0,
        standard_demand_hours=80.0,
        capacity_hours=100.0,
        overtime_cap_hours=20.0,
    )
    assert result["standard_met_hours"] == 40.0
    assert result["overtime_used_hours"] == 20.0
    assert result["uncovered_hours"] == 20.0
    assert result["state"] == "demand_uncovered_after_overtime"


def test_procurement_lead_time_late_probability() -> None:
    # Need-by one standard deviation past the mean:
    # late about 15.87% of the time.
    result = planning.procurement_lead_time_risk(
        mean_lead_weeks=10.0,
        lead_std_weeks=2.0,
        need_by_weeks=12.0,
        expedite_premium_share=0.1,
        order_value_cents=1_000_000,
    )
    assert result["late_probability_share"] == 0.1587
    assert result["expedite_cost_cents"] == 100_000
    assert result["state"] == "lead_time_buffer_adequate"


def test_critical_path_float_remaining() -> None:
    # Deadline 45, critical path 40: five weeks float,
    # three spent on delay, two remain.
    result = planning.critical_path_float(
        critical_path_weeks=40.0,
        parallel_path_weeks=35.0,
        deadline_weeks=45.0,
        delay_weeks=3.0,
    )
    assert result["total_float_weeks"] == 5.0
    assert result["remaining_float_weeks"] == 2.0
    assert result["forecast_finish_weeks"] == 43.0
    assert result["state"] == "float_healthy"


def test_resource_peak_above_capacity() -> None:
    result = planning.resource_levelling_peak(
        peak_demand=120.0,
        average_demand=80.0,
        capacity=100.0,
        weeks_over_capacity=6,
        total_weeks=52,
    )
    assert result["peak_to_average_ratio"] == 1.5
    assert result["peak_over_capacity"] == 20.0
    assert result["state"] == "peak_half_again_the_average"


def test_schedule_risk_percentiles() -> None:
    # Mean 40, std 5, deadline 45: one sigma of buffer,
    # late 15.87%, P80 finish 44.21.
    result = planning.schedule_risk_percentiles(
        mean_duration_weeks=40.0,
        std_weeks=5.0,
        deadline_weeks=45.0,
    )
    assert result["p80_finish_weeks"] == 44.21
    assert result["late_probability_share"] == 0.1587
    assert result["state"] == "deadline_robust_at_p80"


def test_earned_schedule_forecast() -> None:
    # 40% of a 50-week plan earned in 25 weeks: pace
    # 0.8, forecast 62.5 weeks.
    result = planning.earned_schedule_forecast(
        planned_duration_weeks=50.0,
        percent_complete=40.0,
        elapsed_weeks=25.0,
    )
    assert result["earned_schedule_weeks"] == 20.0
    assert result["schedule_pace"] == 0.8
    assert result["forecast_duration_weeks"] == 62.5
    assert result["state"] == "forecast_quarter_beyond_plan"


def test_review_queue_delay() -> None:
    # Eight arrivals against ten reviews a day:
    # utilisation 0.8, mean wait 0.4 days.
    result = planning.review_queue_delay(
        arrivals_per_day=8.0,
        reviews_per_day=10.0,
    )
    assert result["utilisation_share"] == 0.8
    assert result["mean_wait_days"] == 0.4
    assert result["state"] == "queue_wait_material"


def test_learning_curve_hours() -> None:
    # First unit 100 hours at an 80% learning rate:
    # sixteenth unit takes 40.96 hours.
    result = planning.learning_curve_hours(
        first_unit_hours=100.0,
        units=16,
        learning_rate_share=0.8,
    )
    assert result["unit_hours_at_count"] == 40.96
    assert result["state"] == "unit_hours_halved_by_repetition"


def test_critical_chain_buffer() -> None:
    # Twenty-five tasks at std two weeks pool to ten;
    # buffer 16.45 against a forty-week chain.
    result = planning.critical_chain_buffer(
        chain_mean_weeks=40.0,
        task_std_weeks=2.0,
        tasks=25,
    )
    assert result["pooled_std_weeks"] == 10.0
    assert result["project_buffer_weeks"] == 16.45
    assert result["state"] == "buffer_quarter_of_chain"


def test_resource_constrained_duration() -> None:
    # A thousand hours over five crew at 80%
    # productivity and 90% availability: 277.78 hours.
    result = planning.resource_constrained_duration(
        work_hours=1000.0,
        crew=5,
        productivity_share=0.8,
        availability_share=0.9,
        parallel_limit=8,
    )
    assert result["effective_crew"] == 3.6
    assert result["duration_hours"] == 277.78
    assert result["state"] == "resource_plan_workable"


def test_earned_value_indices() -> None:
    # Planned 100, earned 80, spent 100: both indices
    # 0.8, forecast 125 on a 100 budget.
    result = planning.earned_value_indices(
        planned_value_cents=100,
        earned_value_cents=80,
        actual_cost_cents=100,
        budget_at_completion_cents=100,
    )
    assert result["cost_performance_index"] == 0.8
    assert result["forecast_at_completion_cents"] == 125
    assert result["state"] == "over_cost_and_behind_schedule"


def test_contingency_drawdown() -> None:
    # Sixty percent of contingency spent at forty
    # percent complete: burn ratio 1.5.
    result = planning.contingency_drawdown(
        contingency_cents=1_000_000,
        contingency_spent_cents=600_000,
        percent_complete=40.0,
    )
    assert result["burn_ratio"] == 1.5
    assert result["state"] == "contingency_burning_half_again_too_fast"


def test_buffer_consumption() -> None:
    # Fifteen of twenty buffer days at half the work:
    # burn ratio one and a half.
    result = planning.buffer_consumption(
        buffer_days=20.0,
        buffer_consumed_days=15.0,
        work_complete_share=0.5,
    )
    assert result["burn_ratio"] == 1.5
    assert result["state"] == "buffer_burning_half_again_work_rate"


def test_lookahead_reliability() -> None:
    result = planning.lookahead_reliability(
        planned_tasks=40,
        completed_tasks=30,
        constraint_free_share=0.8,
    )
    assert result["percent_plan_complete"] == 0.75
    assert result["state"] == "lookahead_reliable"


def test_constraint_ageing() -> None:
    # Median age sixty days against a six-week
    # lookahead window of forty-two days.
    result = planning.constraint_ageing(
        constraints_open=12,
        median_age_days=60.0,
        lookahead_weeks=6,
    )
    assert result["window_days"] == 42
    assert result["state"] == "constraints_older_than_lookahead"


def test_mobilisation_lead() -> None:
    result = planning.mobilisation_lead(
        notice_days=14,
        mobilisation_days=10,
        window_days=30,
    )
    assert result["total_lead_days"] == 24
    assert result["state"] == "mobilisation_fits_window"


def test_work_front_readiness() -> None:
    result = planning.work_front_readiness(
        fronts_total=10,
        fronts_ready=4,
        crews_available=6,
    )
    assert result["idle_crews"] == 2
    assert result["state"] == "crews_waiting_for_fronts"


def test_permit_lead_time() -> None:
    # Four permits at three weeks, half parallel:
    # seven and a half weeks of approvals.
    result = planning.permit_lead_time(
        permits_needed=4,
        approval_weeks_each=3.0,
        parallel_share=0.5,
        weeks_available=10.0,
    )
    assert result["approval_weeks"] == 7.5
    assert result["state"] == "permits_fit_window"


def test_float_erosion() -> None:
    result = planning.float_erosion(
        original_float_days=40.0,
        remaining_float_days=10.0,
        work_complete_share=0.4,
    )
    assert result["consumed_share"] == 0.75
    assert result["state"] == "float_eroding_ahead_of_progress"


def test_milestone_slippage() -> None:
    result = planning.milestone_slippage(
        milestones_total=20,
        milestones_late=12,
        average_slip_days=10.0,
    )
    assert result["late_share"] == 0.6
    assert result["state"] == "most_milestones_late"


def test_possession_utilisation() -> None:
    result = planning.possession_utilisation(
        possession_hours=10.0,
        productive_hours=4.0,
        setup_hours=3.0,
    )
    assert result["productive_share"] == 0.4
    assert result["state"] == "half_possession_unproductive"


def test_access_conflict_rate() -> None:
    result = planning.access_conflict_rate(
        access_requests=80,
        conflicts=20,
        resolved_share=0.9,
    )
    assert result["conflict_rate"] == 0.25
    assert result["state"] == "quarter_of_access_requests_conflict"


def test_resource_histogram_peak() -> None:
    result = planning.resource_histogram_peak(
        peak_demand=30.0,
        average_demand=12.0,
        capacity=25.0,
    )
    assert result["peak_to_average"] == 2.5
    assert result["state"] == "peak_exceeds_capacity"


def test_schedule_compression_cost() -> None:
    result = planning.schedule_compression_cost(
        days_saved=10.0,
        compression_cost_cents=2_000_000,
        daily_delay_cost_cents=500_000,
    )
    assert result["cost_per_day_cents"] == 200_000
    assert result["state"] == "crashing_cheap_against_delay"


def test_weather_window_reliability() -> None:
    result = planning.weather_window_reliability(
        workable_days=40,
        total_days=90,
        required_days=50,
    )
    assert result["spare_days"] == -10
    assert result["state"] == "weather_window_short_of_requirement"


def test_possession_productivity() -> None:
    result = planning.possession_productivity(
        productive_hours=4.0,
        possession_hours=10.0,
        setup_hours=3.0,
    )
    assert result["productive_share"] == 0.4
    assert result["state"] == "half_possession_unproductive"


def test_access_scaffold_cost() -> None:
    result = planning.access_scaffold_cost(
        scaffold_area_m2=500.0,
        hire_cents_per_m2_week=200,
        weeks_erected=30,
    )
    assert result["total_hire_cents"] == 3_000_000
    assert result["state"] == "scaffold_standing_half_year"


def test_crane_lift_window() -> None:
    result = planning.crane_lift_window(
        lifts_required=120,
        lifts_per_day=8.0,
        window_days=10,
    )
    assert result["capacity_lifts"] == 80.0
    assert result["state"] == "lifts_exceed_window_capacity"


def test_age_cohort_cliff() -> None:
    result = portfolio.age_cohort_cliff(
        bridges_in_cohort=90,
        bridges_total=200,
        cohort_age_years=85,
        design_life_years=100,
    )
    assert result["cohort_share"] == 0.45
    assert result["state"] == "cohort_replacement_wave_coming"


def test_value_at_risk_portfolio() -> None:
    result = portfolio.value_at_risk_portfolio(
        replacement_value_cents=1_000_000_000,
        poor_condition_share=0.3,
        annual_failure_share=0.01,
    )
    assert result["exposed_value_cents"] == 300_000_000
    assert result["state"] == "quarter_of_value_in_poor_condition"


def test_route_criticality() -> None:
    result = portfolio.route_criticality(
        vehicles_per_day=20_000,
        detour_available_share=0.0,
        freight_share=0.3,
    )
    assert result["criticality_score"] == 26_000.0
    assert result["state"] == "critical_lifeline_route"


def test_material_mix_risk() -> None:
    result = portfolio.material_mix_risk(
        steel_share=0.85,
        concrete_share=0.1,
        timber_share=0.05,
    )
    assert result["concentration_index"] == 0.735
    assert result["state"] == "single_material_dominates_stock"


def test_condition_by_material(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    rows = portfolio.condition_by_material(store)
    assert rows[0]["bridges"] == 1
    assert rows[0]["mean_severe_share"] == 0.02
    assert rows[0]["state"] == "material_cohort_sound"


def test_oldest_open_defects_empty(store: Store) -> None:
    assert portfolio.oldest_open_defects(store) == []
