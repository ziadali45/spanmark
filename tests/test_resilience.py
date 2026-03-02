"""Resilience: detour cost and severance risk."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.resilience import (
    allocate_diverted_traffic,
    deferred_closure_cost,
    detour_cost,
    graceful_degradation,
    recovery_curve,
    severance_risk,
    single_point_failure,
)


def test_detour_cost_exact() -> None:
    result = detour_cost(
        vehicles_per_day=20_000.0,
        trucks_share=0.15,
        detour_km=18.0,
        closure_days=30.0,
        detour_capacity_share=0.85,
    )
    assert result["vehicle_km"] == 10_800_000
    assert result["user_cost_cents"] == 319_140_000
    assert result["daily_cost_cents"] == 10_638_000
    assert result["state"] == "detour_strained"


def test_severance_score() -> None:
    result = severance_risk(
        population_served=45_000.0,
        alternative_crossings=0,
        emergency_detour_minutes=55.0,
        freight_tonnes_per_day=6_000.0,
    )
    assert result["severance_score"] == 37.8
    assert result["isolated_population"] == 45_000
    assert result["state"] == "lifeline_moderate"


def test_allocation_fills_quickest_crossing_first() -> None:
    result = allocate_diverted_traffic(
        diverted_vehicles_per_day=10_000.0,
        alternatives=[("far", 6_000.0, 40.0), ("near", 3_000.0, 10.0), ("mid", 4_000.0, 25.0)],
    )
    assert [row["name"] for row in result["allocation"]] == ["near", "mid", "far"]
    assert [row["allocated_vehicles_per_day"] for row in result["allocation"]] == [
        3_000.0,
        4_000.0,
        3_000.0,
    ]
    assert result["mean_extra_minutes"] == 25.0
    assert result["unserved_vehicles_per_day"] == 0.0
    assert result["state"] == "acceptable"


def test_allocation_reports_unserved_demand() -> None:
    result = allocate_diverted_traffic(
        diverted_vehicles_per_day=20_000.0,
        alternatives=[("near", 3_000.0, 10.0), ("far", 6_000.0, 40.0)],
    )
    assert result["served_vehicles_per_day"] == 9_000.0
    assert result["unserved_vehicles_per_day"] == 11_000.0
    assert result["state"] == "demand_unserved_by_alternatives"


def test_deferred_closure_traffic_growth() -> None:
    # Today: 10000 cars * 10 km * 5 days at 18c = 9,000,000.
    # Two years at 10% growth diverts 12100 a day instead.
    result = deferred_closure_cost(
        vehicles_per_day=10_000.0,
        trucks_share=0.0,
        detour_km=10.0,
        closure_days=5.0,
        traffic_growth_pct=10.0,
        duration_growth_pct=0.0,
        defer_years=2,
    )
    assert result["cost_now_cents"] == 9_000_000
    assert result["cost_deferred_cents"] == 10_890_000
    assert result["change_share"] == 0.21
    assert result["state"] == "deferral_grows_closure"


def test_capacity_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        detour_cost(
            vehicles_per_day=20_000.0,
            trucks_share=0.15,
            detour_km=18.0,
            closure_days=30.0,
            detour_capacity_share=3.0,
        )


def test_recovery_curve_trapezoid() -> None:
    # Half capacity at day ten, full at day thirty: lost
    # area is 10 * 0.75 + 20 * 0.25 = 12.5 capacity-days.
    result = recovery_curve(
        partial_reopen_day=10.0,
        partial_capacity_share=0.5,
        full_reopen_day=30.0,
        vehicles_per_day=20_000.0,
    )
    assert result["lost_capacity_days"] == 12.5
    assert result["vehicle_days_displaced"] == 250_000
    assert result["mean_capacity_share"] == 0.5833
    assert result["state"] == "long_tail_to_full_reopening"


def test_single_point_failure_community_severed() -> None:
    result = single_point_failure(
        crossings_total=50,
        crossings_without_alternative=5,
        largest_detour_km=40.0,
        population_severed_max=25_000,
        freight_share_without_alternative=0.2,
    )
    assert result["exposed_crossing_share"] == 0.1
    assert result["state"] == "community_severed_by_one_failure"


def test_graceful_degradation_brittle() -> None:
    result = graceful_degradation(
        capacity_loss_share=0.3,
        traffic_served_share=0.4,
        essential_trips_served_share=0.95,
        degradation_steps=3,
        warning_hours_before_loss=6.0,
    )
    assert result["traffic_served_share"] == 0.4
    assert result["state"] == "small_loss_collapses_service_brittle"


def test_redundancy_value() -> None:
    from spanmark.resilience import redundancy_value

    result = redundancy_value(
        parallel_crossings=0,
        closure_probability_share=0.2,
        severance_cost_cents=100_000_000,
    )
    assert result["severance_probability"] == 0.2
    assert result["state"] == "lifeline_without_redundancy"


def test_recovery_time_objective() -> None:
    from spanmark.resilience import recovery_time_objective

    result = recovery_time_objective(
        recovery_hours=72.0,
        tolerable_hours=24.0,
        hourly_cost_cents=500_000,
    )
    assert result["margin_hours"] == -48.0
    assert result["state"] == "recovery_far_beyond_tolerance"


def test_flood_closure_exposure() -> None:
    from spanmark.resilience import flood_closure_exposure

    result = flood_closure_exposure(
        flood_days_per_year=12.0,
        vehicles_per_day=5000,
        detour_km=20.0,
    )
    assert result["annual_vehicle_km"] == 1_200_000.0
    assert result["state"] == "frequent_flood_closures"


def test_emergency_access_margin() -> None:
    from spanmark.resilience import emergency_access_margin

    result = emergency_access_margin(
        response_minutes=25.0,
        target_minutes=15.0,
        alternative_route_share=0.5,
    )
    assert result["margin_minutes"] == -10.0
    assert result["state"] == "emergency_access_far_beyond_target"
