"""Tests for overload management."""

from spanmark.overload_management import axle_damage_factor, enforcement_benefit


def test_axle_damage_factor() -> None:
    result = axle_damage_factor(axle_load_t=16.4)
    assert result["damage_factor"] == 16.0
    assert result["state"] == "axle_severely_overloaded"


def test_enforcement_benefit() -> None:
    result = enforcement_benefit(
        overweight_share=0.05,
        vehicles_per_day=1000.0,
        average_damage_cost=100.0,
        enforcement_cost_per_day=1000.0,
    )
    assert result["daily_damage_saving"] == 3000.0
    assert result["state"] == "enforcement_pays"
