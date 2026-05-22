"""Tests for seeded cost simulation."""

from spanmark.risk_simulation import simulate_cost_percentiles


def test_simulate_cost_percentiles() -> None:
    first = simulate_cost_percentiles(base_cost=100.0, cost_variation_share=0.2)
    second = simulate_cost_percentiles(base_cost=100.0, cost_variation_share=0.2)
    assert first == second
    assert first["p80_cost"] > first["p50_cost"]
