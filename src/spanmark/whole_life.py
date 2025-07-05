"""Whole-life cost: comparing interventions over decades.

The cheapest repair this year is often the dearest over the
bridge's life. This module discounts future maintenance,
renewal, and user-delay costs back to today so options with
different lives and rhythms compare on one number, and it
states the discount rate beside the answer because that rate
is a policy choice, not a measurement.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
)


def _present_value(amount_cents: float, year: float, rate: float) -> float:
    return amount_cents / (1.0 + rate) ** year


def whole_life_cost(
    *,
    upfront_cents: int,
    annual_maintenance_cents: int,
    renewal_cents: int,
    renewal_interval_years: int,
    horizon_years: int,
    discount_rate_pct: float,
    residual_share: float,
) -> dict[str, Any]:
    """Net present cost of one intervention option."""
    upfront = require_count(upfront_cents, "upfront_cents", max_count=10**12, min_count=0)
    annual = require_count(
        annual_maintenance_cents, "annual_maintenance_cents", max_count=10**12, min_count=0
    )
    renewal = require_count(renewal_cents, "renewal_cents", max_count=10**12, min_count=0)
    interval = require_count(
        renewal_interval_years, "renewal_interval_years", max_count=200, min_count=1
    )
    horizon = require_count(horizon_years, "horizon_years", max_count=200, min_count=1)
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 20.0) / 100.0
    residual = require_finite_range(residual_share, "residual_share", 0.0, 1.0)
    maintenance_pv = sum(
        _present_value(float(annual), float(year), rate) for year in range(1, horizon + 1)
    )
    renewal_years = list(range(interval, horizon, interval))
    renewal_pv = sum(_present_value(float(renewal), float(year), rate) for year in renewal_years)
    # The last renewal still holds unused life at the horizon;
    # credit the share of it the horizon did not consume.
    if renewal_years:
        age_at_horizon = horizon - renewal_years[-1]
        unused_share = max(0.0, (interval - age_at_horizon) / interval)
    else:
        unused_share = max(0.0, (interval - horizon) / interval)
    residual_pv = _present_value(renewal * unused_share * residual, float(horizon), rate)
    total = upfront + maintenance_pv + renewal_pv - residual_pv
    undiscounted = upfront + annual * horizon + renewal * len(renewal_years)
    return {
        "upfront_cents": upfront,
        "maintenance_present_cents": round(maintenance_pv),
        "renewal_present_cents": round(renewal_pv),
        "renewals": len(renewal_years),
        "residual_credit_cents": round(residual_pv),
        "net_present_cents": round(total),
        "undiscounted_cents": undiscounted,
        "equivalent_annual_cents": round(total / horizon),
    }


def option_comparison(
    *,
    first_net_present_cents: int,
    second_net_present_cents: int,
    first_life_years: float,
    second_life_years: float,
) -> dict[str, Any]:
    """Which of two options wins, and by how much per year.

    Present cost alone favours short lives; the annualised
    figure beside it keeps a cheap decade from beating a
    sound half-century on a technicality.
    """
    first = require_positive(
        float(first_net_present_cents), "first_net_present_cents", max_value=10**12
    )
    second = require_positive(
        float(second_net_present_cents), "second_net_present_cents", max_value=10**12
    )
    first_life = require_positive(first_life_years, "first_life_years", max_value=200.0)
    second_life = require_positive(second_life_years, "second_life_years", max_value=200.0)
    first_annual = first / first_life
    second_annual = second / second_life
    margin = abs(first_annual - second_annual) / max(first_annual, second_annual)
    state = first_failure_state(
        (margin < 0.02, "options_indistinguishable"),
        (first_annual < second_annual, "first_option_wins"),
        ok_state="second_option_wins",
    )
    return state_result(
        state,
        first_annual_cents=round(first_annual),
        second_annual_cents=round(second_annual),
        margin_share=round(margin, 4),
    )
