"""Network resilience: what a closure really costs.

A bridge closure is priced in detour kilometres, truck
hours, and the emissions of both. Where no detour exists
the price is severance, which no per-kilometre rate
captures; this module keeps the two apart so a lifeline
crossing is never averaged into a convenience.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    require_below,
    require_cents,
    require_count,
    require_finite_range,
    require_nonempty,
    require_positive,
    require_sample_count,
    require_share,
    require_text,
    verdict_result,
)

CAR_COST_CENTS_PER_KM = 18.0
TRUCK_COST_CENTS_PER_KM = 95.0
CAR_EMISSIONS_KG_PER_KM = 0.19
TRUCK_EMISSIONS_KG_PER_KM = 0.85


def _fleet_totals(car_km: float, truck_km: float) -> tuple[float, float]:
    """User cost and emissions for a car/truck kilometre split."""
    return (
        car_km * CAR_COST_CENTS_PER_KM + truck_km * TRUCK_COST_CENTS_PER_KM,
        car_km * CAR_EMISSIONS_KG_PER_KM + truck_km * TRUCK_EMISSIONS_KG_PER_KM,
    )


def _closure_inputs(
    vehicles_per_day: float, trucks_share: float, detour_km: float, closure_days: float
) -> tuple[float, float, float, float]:
    """Validated traffic, truck share, detour, and duration of a closure.

    Today's closure and the deferred closure price the same
    diversion; validating the quartet once keeps their
    bounds identical, so postponement is priced on growth
    alone and not on a quietly wider input range.
    """
    vehicles = require_positive(vehicles_per_day, "vehicles_per_day", max_value=1_000_000.0)
    trucks = require_share(trucks_share, "trucks_share")
    detour = require_positive(detour_km, "detour_km", max_value=1_000.0)
    days = require_positive(closure_days, "closure_days", max_value=3_650.0)
    return vehicles, trucks, detour, days


def detour_cost(
    *,
    vehicles_per_day: float,
    trucks_share: float,
    detour_km: float,
    closure_days: float,
    detour_capacity_share: float,
) -> dict[str, Any]:
    """User cost and emissions of routing traffic around a closure."""
    vehicles, trucks, detour, days = _closure_inputs(
        vehicles_per_day, trucks_share, detour_km, closure_days
    )
    capacity = require_finite_range(detour_capacity_share, "detour_capacity_share", 0.0, 2.0)
    car_km = vehicles * (1.0 - trucks) * detour * days
    truck_km = vehicles * trucks * detour * days
    cost_cents, emissions_kg = _fleet_totals(car_km, truck_km)
    return verdict_result(
        (capacity < 0.7, "detour_overloaded"),
        (capacity < 1.0, "detour_strained"),
        (detour > 50.0, "detour_long"),
        vehicle_km=round(car_km + truck_km),
        user_cost_cents=round(cost_cents),
        emissions_kg=round(emissions_kg, 1),
        daily_cost_cents=round(cost_cents / days),
    )


def severance_risk(
    *,
    population_served: float,
    alternative_crossings: int,
    emergency_detour_minutes: float,
    freight_tonnes_per_day: float,
) -> dict[str, Any]:
    """Lifeline score where the detour is measured in isolation.

    Population with no alternative crossing, emergency
    minutes added, and daily freight combine into one
    score; each term is capped so a single extreme cannot
    hide the others.
    """
    population = require_positive(population_served, "population_served", max_value=10_000_000.0)
    alternatives = require_count(
        alternative_crossings, "alternative_crossings", max_count=20, min_count=0
    )
    minutes = require_positive(
        emergency_detour_minutes, "emergency_detour_minutes", max_value=600.0
    )
    freight = require_finite_range(
        freight_tonnes_per_day, "freight_tonnes_per_day", 0.0, 1_000_000.0
    )
    isolation = population / (1.0 + alternatives)
    score = min(isolation / 10_000.0, 40.0) + min(minutes / 3.0, 35.0) + min(freight / 400.0, 25.0)
    return verdict_result(
        (score >= 70.0, "lifeline_critical"),
        (score >= 45.0, "lifeline_important"),
        (score >= 25.0, "lifeline_moderate"),
        severance_score=round(score, 1),
        isolated_population=round(isolation),
    )


def allocate_diverted_traffic(
    *,
    diverted_vehicles_per_day: float,
    alternatives: list[tuple[str, float, float]],
) -> dict[str, Any]:
    """Spread diverted traffic over alternative crossings.

    Each alternative is (name, spare vehicles per day, extra
    minutes). Drivers fill the quickest crossing first, so
    allocation walks alternatives in extra-minutes order and
    saturates each before the next — the queue a real closure
    grows, not the even split a spreadsheet prefers. What
    no alternative can take is reported as unserved demand,
    because suppressed trips are a cost too.
    """
    diverted = require_positive(
        diverted_vehicles_per_day, "diverted_vehicles_per_day", max_value=1_000_000.0
    )
    require_nonempty(alternatives, "alternatives")
    cleaned = []
    for name, spare, minutes in alternatives:
        cleaned.append(
            (
                require_text(name, "alternative name"),
                require_finite_range(spare, "spare_vehicles_per_day", 0.0, 1_000_000.0),
                require_finite_range(minutes, "extra_minutes", 0.0, 600.0),
            )
        )
    remaining = diverted
    weighted_minutes = 0.0
    allocation = []
    for name, spare, minutes in sorted(cleaned, key=lambda item: item[2]):
        taken = min(spare, remaining)
        remaining -= taken
        weighted_minutes += taken * minutes
        allocation.append(
            verdict_result(
                (bool(spare) and taken >= spare, "alternative_saturated"),
                ok_state="alternative_has_room",
                name=name,
                extra_minutes=minutes,
                spare_vehicles_per_day=spare,
                allocated_vehicles_per_day=round(taken, 1),
                utilisation_share=round(taken / spare, 4) if spare else None,
            )
        )
    served = diverted - remaining
    return verdict_result(
        (remaining > 0.0, "demand_unserved_by_alternatives"),
        (allocation[-1]["utilisation_share"] == 1.0, "slowest_alternative_saturated"),
        (served > 0.0 and weighted_minutes / served > 30.0, "long_average_detour"),
        diverted_vehicles_per_day=diverted,
        served_vehicles_per_day=round(served, 1),
        unserved_vehicles_per_day=round(remaining, 1),
        mean_extra_minutes=round(weighted_minutes / served, 2) if served else None,
        allocation=allocation,
    )


def deferred_closure_cost(
    *,
    vehicles_per_day: float,
    trucks_share: float,
    detour_km: float,
    closure_days: float,
    traffic_growth_pct: float,
    duration_growth_pct: float,
    defer_years: int,
) -> dict[str, Any]:
    """User cost of the same closure taken years later.

    Deferring a closure does not freeze it: traffic grows
    into the detour and deterioration stretches the work
    itself, so the later closure diverts more vehicles for
    more days. Pricing both growths against today's closure
    states what postponement actually buys.
    """
    vehicles, trucks, detour, days = _closure_inputs(
        vehicles_per_day, trucks_share, detour_km, closure_days
    )
    traffic_growth = require_finite_range(traffic_growth_pct, "traffic_growth_pct", -20.0, 50.0)
    duration_growth = require_finite_range(duration_growth_pct, "duration_growth_pct", -20.0, 50.0)
    years = require_count(defer_years, "defer_years", max_count=30, min_count=0)

    def closure_cost(daily_vehicles: float, duration: float) -> float:
        car_km = daily_vehicles * (1.0 - trucks) * detour * duration
        truck_km = daily_vehicles * trucks * detour * duration
        cost, _emissions = _fleet_totals(car_km, truck_km)
        return cost

    cost_now = closure_cost(vehicles, days)
    later_vehicles = vehicles * (1.0 + traffic_growth / 100.0) ** years
    later_days = days * (1.0 + duration_growth / 100.0) ** years
    cost_later = closure_cost(later_vehicles, later_days)
    change_share = (cost_later - cost_now) / cost_now if cost_now else 0.0
    return verdict_result(
        (years == 0, "closing_now_no_deferral"),
        (change_share > 0.25, "deferral_grows_closure_sharply"),
        (change_share > 0.0, "deferral_grows_closure"),
        (change_share < 0.0, "deferral_shrinks_closure"),
        ok_state="deferral_neutral",
        cost_now_cents=round(cost_now),
        cost_deferred_cents=round(cost_later),
        deferred_vehicles_per_day=round(later_vehicles, 1),
        deferred_closure_days=round(later_days, 2),
        change_share=round(change_share, 4),
    )


def recovery_curve(
    *,
    partial_reopen_day: float,
    partial_capacity_share: float,
    full_reopen_day: float,
    vehicles_per_day: float,
) -> dict[str, Any]:
    """Lost capacity while a crossing recovers in two stages.

    Reopening is rarely a single morning: one lane under
    signals first, full width weeks later. The area between
    the capacity curve and full capacity is the true
    closure, in capacity-days, and multiplying by daily
    traffic turns it into vehicle-days of demand the network
    had to absorb elsewhere. A plan that reaches half
    capacity quickly can beat a plan that reopens fully a
    week sooner, which the trapezoid states plainly.
    """
    partial_day = require_positive(partial_reopen_day, "partial_reopen_day", max_value=3_650.0)
    partial_share = require_share(partial_capacity_share, "partial_capacity_share")
    full_day = require_positive(full_reopen_day, "full_reopen_day", max_value=3_650.0)
    vehicles = require_positive(vehicles_per_day, "vehicles_per_day", max_value=1_000_000.0)
    require_below(partial_day, "partial_reopen_day", full_day, "full_reopen_day", allow_equal=True)
    first_stage_lost = partial_day * (1.0 - partial_share / 2.0)
    second_stage_lost = (full_day - partial_day) * (1.0 - partial_share) / 2.0
    lost_capacity_days = first_stage_lost + second_stage_lost
    equivalent_full_closure = lost_capacity_days
    return verdict_result(
        (partial_share >= 0.75, "partial_reopening_restores_most_capacity"),
        (full_day - partial_day > partial_day, "long_tail_to_full_reopening"),
        (partial_share < 0.25, "partial_reopening_token_only"),
        ok_state="staged_recovery_balanced",
        lost_capacity_days=round(lost_capacity_days, 2),
        equivalent_full_closure_days=round(equivalent_full_closure, 2),
        vehicle_days_displaced=round(lost_capacity_days * vehicles),
        mean_capacity_share=round(1.0 - lost_capacity_days / full_day, 4),
    )


def single_point_failure(
    *,
    crossings_total: int,
    crossings_without_alternative: int,
    largest_detour_km: float,
    population_severed_max: int,
    freight_share_without_alternative: float,
) -> dict[str, Any]:
    """Where one bridge failure severs a community or freight route.

    Redundancy is the difference between an incident
    and a severance. Crossings without an alternative
    state the exposure count; population severed states
    its human size; freight share states whether supply
    chains share the fate. Detour length decides
    whether the alternative is real: a hundred-kilometre
    detour is an alternative on a map and a severance
    for daily life, so it is judged beside the counts,
    not after them.
    """
    total = require_finite_range(float(crossings_total), "crossings_total", 1.0, 1_000_000.0)
    exposed = require_finite_range(
        float(crossings_without_alternative), "crossings_without_alternative", 0.0, 1_000_000.0
    )
    detour = require_finite_range(largest_detour_km, "largest_detour_km", 0.0, 10_000.0)
    population = require_finite_range(
        float(population_severed_max), "population_severed_max", 0.0, 100_000_000.0
    )
    freight = require_finite_range(
        freight_share_without_alternative, "freight_share_without_alternative", 0.0, 1.0
    )
    exposed_share = exposed / total
    return verdict_result(
        (population >= 10_000 and exposed > 0, "community_severed_by_one_failure"),
        (freight >= 0.5, "freight_route_single_point_failure"),
        (detour >= 100.0 and exposed > 0, "alternative_exists_only_on_map"),
        (exposed_share >= 0.2, "fifth_of_crossings_without_alternative"),
        ok_state="network_has_alternatives",
        exposed_crossing_share=round(exposed_share, 4),
        largest_detour_km=detour,
        population_severed_max=int(population),
    )


def graceful_degradation(
    *,
    capacity_loss_share: float,
    traffic_served_share: float,
    essential_trips_served_share: float,
    degradation_steps: int,
    warning_hours_before_loss: float,
) -> dict[str, Any]:
    """Whether capacity loss degrades service or collapses it.

    Resilient networks lose capacity in steps users
    can plan around; brittle ones serve everything
    until they serve nothing. Served share against
    capacity loss states the slope; essential trips
    state whether priority survives; warning hours
    state whether degradation arrives announced.
    """
    loss = require_share(capacity_loss_share, "capacity_loss_share")
    served = require_share(traffic_served_share, "traffic_served_share")
    essential = require_share(essential_trips_served_share, "essential_trips_served_share")
    steps = require_finite_range(float(degradation_steps), "degradation_steps", 0.0, 100_000.0)
    warning = require_finite_range(
        warning_hours_before_loss, "warning_hours_before_loss", 0.0, 100_000.0
    )
    return verdict_result(
        (essential < 0.9, "essential_trips_not_protected"),
        (loss < 0.5 and served < 0.5, "small_loss_collapses_service_brittle"),
        (steps <= 1 and loss > 0, "single_step_from_full_to_nothing"),
        (warning < 1.0 and loss >= 0.3, "capacity_loss_arrives_unannounced"),
        ok_state="degradation_graceful",
        capacity_loss_share=loss,
        traffic_served_share=served,
        essential_trips_served_share=essential,
    )


def redundancy_value(
    *,
    parallel_crossings: int,
    closure_probability_share: float,
    severance_cost_cents: int,
) -> dict[str, Any]:
    """Parallel crossings against severance cost.

    Each parallel crossing cuts severance
    probability. Expected cost states the
    value of redundancy.
    """
    crossings = require_count(
        parallel_crossings, "parallel_crossings", max_count=10_000, min_count=0
    )
    probability = require_share(closure_probability_share, "closure_probability_share")
    severance = require_cents(severance_cost_cents, "severance_cost_cents")
    severance_probability = probability ** (crossings + 1)
    return verdict_result(
        (crossings == 0 and probability >= 0.1, "lifeline_without_redundancy"),
        (severance_probability >= 0.01, "severance_probability_material"),
        ok_state="redundancy_adequate",
        severance_probability=round(severance_probability, 6),
        expected_severance_cents=round(severance_probability * severance),
    )


def recovery_time_objective(
    *,
    recovery_hours: float,
    tolerable_hours: float,
    hourly_cost_cents: int,
) -> dict[str, Any]:
    """Recovery time against tolerable outage.

    Recovery slower than tolerance converts
    incident into crisis. Margin and cost
    state the gap.
    """
    recovery = require_positive(recovery_hours, "recovery_hours", max_value=8760.0)
    tolerable = require_positive(tolerable_hours, "tolerable_hours", max_value=8760.0)
    hourly = require_cents(hourly_cost_cents, "hourly_cost_cents")
    return verdict_result(
        (recovery > tolerable * 2.0, "recovery_far_beyond_tolerance"),
        (recovery > tolerable, "recovery_beyond_tolerance"),
        ok_state="recovery_within_tolerance",
        margin_hours=round(tolerable - recovery, 4),
        outage_cost_cents=round(recovery * hourly),
    )


def flood_closure_exposure(
    *,
    flood_days_per_year: float,
    vehicles_per_day: int,
    detour_km: float,
) -> dict[str, Any]:
    """Annual flood closure detour burden.

    Recurring flood closures tax the network
    yearly. Vehicle-kilometres state the tax.
    """
    days = require_positive(flood_days_per_year, "flood_days_per_year", max_value=366.0)
    vehicles = require_sample_count(vehicles_per_day, "vehicles_per_day")
    detour = require_positive(detour_km, "detour_km", max_value=100_000.0)
    burden = days * vehicles * detour
    return verdict_result(
        (burden >= 5_000_000, "flood_detour_burden_severe"),
        (days >= 10.0, "frequent_flood_closures"),
        ok_state="flood_exposure_modest",
        annual_vehicle_km=round(burden, 4),
        closure_share=round(days / 365.0, 4),
    )


def emergency_access_margin(
    *,
    response_minutes: float,
    target_minutes: float,
    alternative_route_share: float,
) -> dict[str, Any]:
    """Emergency response time against target.

    Slow emergency access costs lives.
    Margin and alternatives state cover.
    """
    response = require_positive(response_minutes, "response_minutes", max_value=10_000.0)
    target = require_positive(target_minutes, "target_minutes", max_value=10_000.0)
    alternative = require_share(alternative_route_share, "alternative_route_share")
    return verdict_result(
        (response > target * 1.5, "emergency_access_far_beyond_target"),
        (response > target, "emergency_access_beyond_target"),
        ok_state="emergency_access_within_target",
        margin_minutes=round(target - response, 4),
        alternative_route_share=alternative,
    )
