"""Tests for spares reorder point."""

from spanmark.spares_stock import reorder_point


def test_reorder_point() -> None:
    result = reorder_point(
        demand_per_month=2.0,
        demand_deviation=1.0,
        lead_time_months=4.0,
    )
    assert result["cycle_stock_units"] == 8.0
    assert result["safety_stock_units"] == 3.3
    assert result["reorder_point_units"] == 11.3


def test_economic_order_quantity() -> None:
    from spanmark.spares_stock import economic_order_quantity

    result = economic_order_quantity(
        annual_demand_units=24.0,
        order_cost=500.0,
        holding_cost_per_unit_year=100.0,
    )
    assert result["order_quantity_units"] > 0.0
    assert result["orders_per_year"] > 0.0
