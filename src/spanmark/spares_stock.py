"""Spares stock: bearings and joints on the shelf.

Long-lead spares decide whether a failure is a
weekend swap or a season of restriction. Reorder
points from demand variability state shelf policy.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def reorder_point(
    *,
    demand_per_month: float,
    demand_deviation: float,
    lead_time_months: float,
    service_z: float = 1.65,
) -> dict[str, Any]:
    """Reorder point and safety stock for a spare part.

    Safety stock covers demand variability over lead
    time at the chosen service level; cycle stock
    covers mean demand until the order lands.
    """
    require_positive_fields(
        demand_per_month=demand_per_month,
        lead_time_months=lead_time_months,
        service_z=service_z,
    )
    if demand_deviation < 0.0:
        raise ValidationError("demand deviation must not be negative")
    cycle_stock = demand_per_month * lead_time_months
    safety_stock = service_z * demand_deviation * math.sqrt(lead_time_months)
    point = cycle_stock + safety_stock
    if safety_stock > cycle_stock:
        state = "safety_stock_dominates_variability_high"
    else:
        state = "stock_policy_ordinary"
    return {
        "state": state,
        "reorder_point_units": round(point, 4),
        "safety_stock_units": round(safety_stock, 4),
        "cycle_stock_units": round(cycle_stock, 4),
    }


def economic_order_quantity(
    *,
    annual_demand_units: float,
    order_cost: float,
    holding_cost_per_unit_year: float,
) -> dict[str, Any]:
    """Order size balancing ordering against holding cost.

    Frequent small orders waste procurement effort;
    rare large orders tie cash in shelf stock. The
    optimum states orders per year alongside size.
    """
    require_positive_fields(
        annual_demand_units=annual_demand_units,
        order_cost=order_cost,
        holding_cost_per_unit_year=holding_cost_per_unit_year,
    )
    quantity = math.sqrt(2.0 * annual_demand_units * order_cost / holding_cost_per_unit_year)
    orders_per_year = annual_demand_units / quantity
    annual_cost = orders_per_year * order_cost + quantity / 2.0 * holding_cost_per_unit_year
    return {
        "state": "order_quantity_optimised",
        "order_quantity_units": round(quantity, 4),
        "orders_per_year": round(orders_per_year, 4),
        "annual_stock_cost": round(annual_cost, 4),
    }
