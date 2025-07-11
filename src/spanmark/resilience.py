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
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

CAR_COST_CENTS_PER_KM = 18.0
TRUCK_COST_CENTS_PER_KM = 95.0
CAR_EMISSIONS_KG_PER_KM = 0.19
TRUCK_EMISSIONS_KG_PER_KM = 0.85


def detour_cost(
    *,
    vehicles_per_day: float,
    trucks_share: float,
    detour_km: float,
    closure_days: float,
    detour_capacity_share: float,
) -> dict[str, Any]:
    """User cost and emissions of routing traffic around a closure."""
    vehicles = require_positive(vehicles_per_day, "vehicles_per_day", max_value=1_000_000.0)
    trucks = require_finite_range(trucks_share, "trucks_share", 0.0, 1.0)
    detour = require_positive(detour_km, "detour_km", max_value=1_000.0)
    days = require_positive(closure_days, "closure_days", max_value=3_650.0)
    capacity = require_finite_range(detour_capacity_share, "detour_capacity_share", 0.0, 2.0)
    car_km = vehicles * (1.0 - trucks) * detour * days
    truck_km = vehicles * trucks * detour * days
    cost_cents = car_km * CAR_COST_CENTS_PER_KM + truck_km * TRUCK_COST_CENTS_PER_KM
    emissions_kg = car_km * CAR_EMISSIONS_KG_PER_KM + truck_km * TRUCK_EMISSIONS_KG_PER_KM
    state = first_failure_state(
        (capacity < 0.7, "detour_overloaded"),
        (capacity < 1.0, "detour_strained"),
        (detour > 50.0, "detour_long"),
    )
    return state_result(
        state,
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
    alternatives = require_finite_range(
        float(alternative_crossings), "alternative_crossings", 0.0, 20.0
    )
    minutes = require_positive(
        emergency_detour_minutes, "emergency_detour_minutes", max_value=600.0
    )
    freight = require_finite_range(
        freight_tonnes_per_day, "freight_tonnes_per_day", 0.0, 1_000_000.0
    )
    isolation = population / (1.0 + alternatives)
    score = min(isolation / 10_000.0, 40.0) + min(minutes / 3.0, 35.0) + min(freight / 400.0, 25.0)
    state = first_failure_state(
        (score >= 70.0, "lifeline_critical"),
        (score >= 45.0, "lifeline_important"),
        (score >= 25.0, "lifeline_moderate"),
    )
    return state_result(
        state,
        severance_score=round(score, 1),
        isolated_population=round(isolation),
    )
