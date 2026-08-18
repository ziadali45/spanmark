from __future__ import annotations

import pytest

from spanmark import contractors, renewal, scheduling, structure, work_orders
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_span


def _scheduled_order(
    store: Store, bridge_id: int, contractor_id: int, code: str, start: str, end: str
) -> dict:
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code=code,
        bridge_id=bridge_id,
        title=f"Work {code}",
        priority="normal",
        estimated_cents=10_000,
        planned_start=start,
        planned_end=end,
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    return work_orders.assign_contractor(
        store,
        actor=ACTOR,
        order_id=order["id"],
        contractor_id=contractor_id,
        start_on=start,
    )


def test_contractor_overlap_detection(store: Store) -> None:
    bridge = make_bridge(store)
    contractor = contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry="2027-12-31",
    )
    _scheduled_order(store, bridge["id"], contractor["id"], "WO-1", "2026-04-01", "2026-04-10")
    _scheduled_order(store, bridge["id"], contractor["id"], "WO-2", "2026-04-05", "2026-04-15")
    overlaps = scheduling.contractor_overlaps(store)
    assert len(overlaps) == 1
    assert overlaps[0]["first_code"] == "WO-1"
    calendar = scheduling.contractor_calendar(
        store, contractor["id"], starts_on="2026-04-01", ends_on="2026-04-30"
    )
    assert [row["code"] for row in calendar] == ["WO-1", "WO-2"]
    bridge_calendar = scheduling.bridge_work_calendar(
        store, bridge["id"], starts_on="2026-04-01", ends_on="2026-04-30"
    )
    assert len(bridge_calendar) == 2
    assert bridge_calendar[0]["item"] == "work"


def test_crew_day_route_orders_square() -> None:
    result = scheduling.crew_day_route(
        depot=(0.0, 0.0),
        visits=[("C", 0.0, 4.0), ("B", 3.0, 4.0), ("A", 3.0, 0.0)],
    )
    assert result["order"] == ["A", "B", "C"]
    assert result["route_km"] == 14.0
    assert result["longest_leg_km"] == 4.0


def test_crew_day_route_single_visit_returns_home() -> None:
    result = scheduling.crew_day_route(depot=(0.0, 0.0), visits=[("only", 6.0, 8.0)])
    assert result["order"] == ["only"]
    assert result["route_km"] == 20.0
    assert result["longest_leg_km"] == 10.0


def test_renewal_candidates_from_severe_share(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=40.0,
        cs2=30.0,
        cs3=20.0,
        cs4=10.0,
    )
    candidates = renewal.renewal_candidates(store, horizon_years=10, threshold_pct=15.0)
    assert len(candidates) == 1
    assert candidates[0]["current_cs4_pct"] == 10.0
    assert candidates[0]["forecast_cs4_pct"] >= 15.0
    assert candidates[0]["estimated_cents"] > 0
    programme = renewal.renewal_programme(store, horizon_years=10)
    assert programme["candidates"] == 1
    assert programme["by_bridge_cents"]["BR-001"] == programme["total_estimated_cents"]


def test_renewal_empty_when_healthy(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=98.0,
        cs2=2.0,
        cs3=0.0,
        cs4=0.0,
    )
    assert renewal.renewal_candidates(store, horizon_years=5) == []


def test_deferral_cost_growth_matches_discount() -> None:
    # Quantity grows 10% a year, discount 10%: two years out
    # the nominal 121000 discounts back to today's 100000.
    result = renewal.deferral_cost(
        severe_quantity=100.0,
        rate_cents_per_unit=1_000,
        quantity_growth_pct=10.0,
        cost_escalation_pct=0.0,
        discount_pct=10.0,
        defer_years=2,
    )
    assert result["cost_now_cents"] == 100_000
    assert result["deferred_quantity"] == 121.0
    assert result["deferred_present_cents"] == 100_000
    assert result["state"] == "deferral_roughly_neutral"


def test_deferral_cost_escalation_wins() -> None:
    # No discounting: growth and escalation only add cost.
    result = renewal.deferral_cost(
        severe_quantity=100.0,
        rate_cents_per_unit=1_000,
        quantity_growth_pct=10.0,
        cost_escalation_pct=10.0,
        discount_pct=0.0,
        defer_years=1,
    )
    assert result["deferred_present_cents"] == 121_000
    assert result["change_share"] == 0.21
    assert result["state"] == "deferral_costs_more_than_it_saves"


def test_crew_day_capacity_fits() -> None:
    # Work 240 + travel 60 + breaks 30 = 330 of a 480 shift.
    result = scheduling.crew_day_capacity(
        visits=4,
        minutes_per_visit=60.0,
        route_km=30.0,
        average_speed_kmh=30.0,
        shift_minutes=480,
        break_minutes=30,
    )
    assert result["total_minutes"] == 330.0
    assert result["slack_minutes"] == 150.0
    assert result["utilisation_share"] == 0.6875
    assert result["state"] == "day_well_loaded"


def test_crew_day_capacity_overruns() -> None:
    result = scheduling.crew_day_capacity(
        visits=8,
        minutes_per_visit=60.0,
        route_km=30.0,
        average_speed_kmh=30.0,
        shift_minutes=480,
        break_minutes=30,
    )
    assert result["slack_minutes"] == -90.0
    assert result["state"] == "day_overruns_the_shift"


def test_critical_path_float() -> None:
    # Scaffold (5) then bearings (10) then reopen (2) is
    # seventeen days; painting (4) after scaffold floats
    # six days against the bearing chain.
    result = scheduling.critical_path(
        tasks=[
            ("scaffold", 5.0, ()),
            ("bearings", 10.0, ("scaffold",)),
            ("painting", 4.0, ("scaffold",)),
            ("reopen", 2.0, ("bearings", "painting")),
        ]
    )
    assert result["project_days"] == 17.0
    assert result["critical_tasks"] == ["scaffold", "bearings", "reopen"]
    painting = next(row for row in result["schedule"] if row["task"] == "painting")
    assert painting["float_days"] == 6.0


def test_partial_renewal_break_even() -> None:
    # Full renewal annualises at 180000/60 = 3000 per unit;
    # patching at 90000/15 = 6000 per severe unit, so the
    # break-even severe share is exactly one half.
    result = renewal.partial_renewal_economics(
        element_quantity=100.0,
        severe_share=0.6,
        full_rate_cents_per_unit=180_000,
        patch_rate_cents_per_unit=90_000,
        patch_life_years=15.0,
        full_life_years=60.0,
    )
    assert result["break_even_severe_share"] == 0.5
    assert result["patch_annual_cents"] == 360_000
    assert result["full_annual_cents"] == 300_000
    assert result["state"] == "full_renewal_cheaper_per_year"


def test_schedule_slack_weather_overruns() -> None:
    result = scheduling.schedule_slack(
        project_days=28.0,
        window_days=30.0,
        critical_share=0.4,
        weather_lost_days_expected=4.0,
        float_days_total=60.0,
        tasks=20,
    )
    assert result["margin_days"] == 2.0
    assert result["float_per_task_days"] == 3.0
    assert result["state"] == "weather_alone_overruns_window"


def test_renewal_bunching_wave_exceeds_budgets() -> None:
    result = renewal.renewal_bunching(
        renewals_due_next_five_years_cents=600_000_000,
        renewals_due_years_six_to_ten_cents=200_000_000,
        annual_budget_cents=100_000_000,
        largest_single_renewal_cents=50_000_000,
        bridges_due_same_year_max=12,
    )
    assert result["near_wave_years_of_budget"] == 6.0
    assert result["state"] == "five_year_wave_exceeds_five_budgets"


def test_schedule_adherence_estimation() -> None:
    result = scheduling.schedule_adherence(
        tasks_planned=100,
        tasks_started_on_time=90,
        tasks_finished_on_time=40,
        median_slip_days=14.0,
        rescheduled_share=0.2,
    )
    assert result["finished_on_time_share"] == 0.4
    assert result["state"] == "estimation_fails_finishes_late"


def test_renewal_timing_deferral_risk() -> None:
    result = renewal.renewal_timing_value(
        renew_now_cents=100_000_000,
        renew_later_cents=95_000_000,
        years_deferred=5.0,
        interim_maintenance_cents_per_year=1_000_000,
        risk_cost_cents_per_year=3_000_000,
    )
    assert result["saving_cents"] == -15_000_000
    assert result["state"] == "deferral_carries_risk_not_saving"


def test_renewal_strategy_summary() -> None:
    result = renewal.renewal_strategy_summary(
        renewals_per_year=5,
        stock_total=1000,
        design_life_years=100,
        extension_cost_cents=20_000_000,
        replacement_cents=100_000_000,
        years_gained=25,
    )
    assert result["steady_state_per_year"] == 10.0
    assert result["extension_per_year_cents"] == 800_000
    assert result["state"] == "renewal_rate_far_below_steady_state"


def test_programme_readiness_summary() -> None:
    result = scheduling.programme_readiness_summary(
        travel_hours=6.0,
        inspection_hours=4.0,
        bridges_visited=5,
        permits_ready=8,
        permits_needed=10,
        lead_days_available=30,
        lead_days_required=45,
    )
    assert result["travel_share"] == 0.6
    assert result["lead_margin_days"] == -15
    assert result["state"] == "permit_lead_time_insufficient"


def test_renewal_decision_summary() -> None:
    result = renewal.renewal_decision_summary(
        renewals_due_cents=100_000_000,
        funding_cents=40_000_000,
        deferral_penalty_share=0.1,
        interim_cost_cents=10_000_000,
        renewal_cents=100_000_000,
        years_bought=10,
        renewal_life_years=50,
    )
    assert result["gap_cents"] == 60_000_000
    assert result["penalty_cents"] == 6_000_000
    assert result["interim_per_year_cents"] == 1_000_000
    assert result["state"] == "renewals_half_funded"


def test_schedule_resilience_summary() -> None:
    result = scheduling.schedule_resilience_summary(
        crew_days_booked=110.0,
        crew_days_available=100.0,
        overtime_share=0.15,
        planned_days=200,
        weather_loss_share=0.1,
        float_days=15,
    )
    assert result["utilisation_share"] == 1.1
    assert result["expected_loss_days"] == 20.0
    assert result["state"] == "crews_overbooked"


def test_crew_day_route_two_opt_uncrosses() -> None:
    result = scheduling.crew_day_route(
        depot=(0.0, 0.0),
        visits=[
            ("A", 2.0, 0.0),
            ("B", 3.0, 1.0),
            ("C", 3.0, -1.0),
            ("D", 5.0, 0.0),
            ("E", 6.0, 1.0),
            ("F", 6.0, -1.0),
        ],
    )
    assert result["visits"] == 6
    assert result["order"] == ["A", "C", "F", "E", "D", "B"]
    assert result["route_km"] == 15.227
    assert result["state"] == "route_optimised"


def test_critical_path_validation() -> None:
    with pytest.raises(ValidationError, match="duplicate task"):
        scheduling.critical_path(tasks=[("a", 1.0, ()), ("a", 2.0, ())])
    with pytest.raises(ValidationError, match="depends on unknown task"):
        scheduling.critical_path(tasks=[("a", 1.0, ("missing",))])
    with pytest.raises(ValidationError, match="cycle"):
        scheduling.critical_path(tasks=[("a", 1.0, ("b",)), ("b", 1.0, ("a",))])
