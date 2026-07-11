"""Tolling systems: revenue, elasticity, and collection.

Tolled crossings fund themselves from users.
Price elasticity and collection cost state net
revenue.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def toll_revenue(
    *,
    vehicles_per_day: float,
    toll_per_vehicle: float,
    elasticity: float = -0.3,
    reference_toll: float = 5.0,
    collection_cost_share: float = 0.15,
) -> dict[str, Any]:
    """Net toll revenue with demand elasticity.

    Higher tolls suppress trips; elasticity and
    collection share state net income.
    """
    require_nonnegative_fields(vehicles_per_day=vehicles_per_day, toll_per_vehicle=toll_per_vehicle)
    require_positive_fields(reference_toll=reference_toll)
    demand_factor = (toll_per_vehicle / reference_toll) ** elasticity if toll_per_vehicle else 1.0
    paying_vehicles = vehicles_per_day * demand_factor
    gross_daily = paying_vehicles * toll_per_vehicle
    net_annual = gross_daily * 365.0 * (1.0 - collection_cost_share)
    return {
        "state": "revenue_forecast",
        "paying_vehicles_per_day": round(paying_vehicles, 4),
        "gross_daily_revenue": round(gross_daily, 4),
        "net_annual_revenue": round(net_annual, 4),
    }


def toll_plaza_capacity(
    *,
    lanes: int,
    service_seconds_per_vehicle: float,
    peak_vehicles_per_hour: float,
) -> dict[str, Any]:
    """Toll plaza throughput against peak demand.

    Service time per vehicle states lanes needed
    to avoid plaza queues spilling onto the bridge.
    """
    require_positive_fields(
        lanes=float(lanes),
        service_seconds_per_vehicle=service_seconds_per_vehicle,
        peak_vehicles_per_hour=peak_vehicles_per_hour,
    )
    capacity_per_lane = 3600.0 / service_seconds_per_vehicle
    total_capacity = capacity_per_lane * lanes
    utilisation = peak_vehicles_per_hour / total_capacity
    if utilisation > 1.0:
        state = "plaza_capacity_exceeded_queues"
    elif utilisation > 0.85:
        state = "plaza_margin_thin"
    else:
        state = "plaza_capacity_adequate"
    return {
        "state": state,
        "capacity_vehicles_per_hour": round(total_capacity, 4),
        "utilisation": round(utilisation, 4),
    }
