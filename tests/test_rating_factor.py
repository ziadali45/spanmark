"""Load rating factor and posting screening."""

from __future__ import annotations

import pytest

from spanmark import rating_factor


def test_rating_factor_arithmetic() -> None:
    # (1000 - 1.25*400) / (1.75*200) = 500/350.
    factor = rating_factor.rating_factor(
        capacity_knm=1000.0, dead_load_knm=400.0, live_load_knm=200.0
    )
    assert factor == pytest.approx(1.4286, abs=0.001)


def test_posting_scales_with_factor() -> None:
    result = rating_factor.posting_assessment(
        capacity_knm=900.0, dead_load_knm=400.0, live_load_knm=250.0, vehicle_weight_t=40.0
    )
    # (900-500)/(1.75*250) = 0.914; posted at 36.6 t.
    assert result["state"] == "posting_required"
    assert result["posted_weight_t"] == pytest.approx(36.57, abs=0.05)
    sound = rating_factor.posting_assessment(
        capacity_knm=2000.0, dead_load_knm=400.0, live_load_knm=250.0, vehicle_weight_t=40.0
    )
    assert sound["state"] == "no_posting"
    assert sound["posted_weight_t"] is None


def test_rating_sensitivity_durable() -> None:
    result = rating_factor.rating_sensitivity(
        capacity_knm=10_000.0,
        dead_load_knm=2_000.0,
        live_load_knm=2_000.0,
        vehicle_weight_t=40.0,
        deterioration_rate_share_per_year=0.01,
    )
    assert result["current_rating_factor"] == 2.1429
    assert result["break_even_capacity_loss_share"] == 0.4
    assert result["years_until_posting"] == 40.0
    assert result["state"] == "rating_margin_durable"
    scenarios = result["scenarios"]
    assert isinstance(scenarios, list)
    assert scenarios[3]["rating_factor"] == 1.5714


def test_rating_sensitivity_posting_soon() -> None:
    result = rating_factor.rating_sensitivity(
        capacity_knm=6_500.0,
        dead_load_knm=2_000.0,
        live_load_knm=2_000.0,
        vehicle_weight_t=40.0,
        deterioration_rate_share_per_year=0.02,
    )
    assert result["current_rating_factor"] == 1.1429
    assert result["years_until_posting"] == 3.85
    assert result["state"] == "posting_within_five_years_at_current_rate"
