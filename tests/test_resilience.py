"""Resilience: detour cost and severance risk."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.resilience import detour_cost, severance_risk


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


def test_capacity_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        detour_cost(
            vehicles_per_day=20_000.0,
            trucks_share=0.15,
            detour_km=18.0,
            closure_days=30.0,
            detour_capacity_share=3.0,
        )
