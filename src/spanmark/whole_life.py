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
    require_share,
    state_result,
)


def _cents_count(value: int, field: str) -> int:
    """A whole-life money input: integer cents, never negative."""
    return require_count(value, field, max_count=10**12, min_count=0)


def _present_value(amount_cents: float, year: float, rate: float) -> float:
    discounted: float = amount_cents / (1.0 + rate) ** year
    return discounted


def _equivalent_annual_cents(net_present: float, horizon: int, rate: float) -> float:
    """Level yearly payment with the same present value.

    Dividing by the horizon pretends a cent in year sixty
    costs what a cent today costs; the capital-recovery
    factor charges the discount rate on the outstanding
    balance, so options annualise honestly.
    """
    if rate == 0.0:
        return net_present / horizon
    growth: float = (1.0 + rate) ** horizon
    return net_present * rate * growth / (growth - 1.0)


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
    upfront = _cents_count(upfront_cents, "upfront_cents")
    annual = _cents_count(annual_maintenance_cents, "annual_maintenance_cents")
    renewal = _cents_count(renewal_cents, "renewal_cents")
    interval = require_count(
        renewal_interval_years, "renewal_interval_years", max_count=200, min_count=1
    )
    horizon = require_count(horizon_years, "horizon_years", max_count=200, min_count=1)
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 20.0) / 100.0
    residual = require_share(residual_share, "residual_share")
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
        "equivalent_annual_cents": round(_equivalent_annual_cents(total, horizon, rate)),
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


def cost_sensitivity(
    *,
    upfront_cents: int,
    annual_maintenance_cents: int,
    renewal_cents: int,
    renewal_interval_years: int,
    horizon_years: int,
    discount_rate_pct: float,
    residual_share: float,
    swing_share: float = 0.2,
) -> dict[str, Any]:
    """Which assumption the whole-life answer actually rests on.

    Each money input and the discount rate swing by the same
    share in turn, holding the rest at base; the tornado
    ranking by swing width names the estimate worth arguing
    about and the ones that barely move the answer.
    """
    swing = require_share(swing_share, "swing_share")
    base_inputs: dict[str, Any] = {
        "upfront_cents": upfront_cents,
        "annual_maintenance_cents": annual_maintenance_cents,
        "renewal_cents": renewal_cents,
        "renewal_interval_years": renewal_interval_years,
        "horizon_years": horizon_years,
        "discount_rate_pct": discount_rate_pct,
        "residual_share": residual_share,
    }
    base = whole_life_cost(**base_inputs)["net_present_cents"]
    drivers = []
    for field in (
        "upfront_cents",
        "annual_maintenance_cents",
        "renewal_cents",
        "discount_rate_pct",
    ):
        outcomes = []
        for factor in (1.0 - swing, 1.0 + swing):
            varied = dict(base_inputs)
            raw = float(base_inputs[field]) * factor
            varied[field] = raw if field == "discount_rate_pct" else round(raw)
            outcomes.append(whole_life_cost(**varied)["net_present_cents"])
        drivers.append(
            {
                "input": field,
                "low_net_present_cents": min(outcomes),
                "high_net_present_cents": max(outcomes),
                "swing_cents": max(outcomes) - min(outcomes),
            }
        )
    drivers.sort(key=lambda item: -int(item["swing_cents"]))
    return {
        "base_net_present_cents": base,
        "swing_share": swing,
        "dominant_input": drivers[0]["input"],
        "drivers": drivers,
    }


def _option_present_cents(upfront: int, annual: int, horizon: int, rate: float) -> float:
    return upfront + sum(
        _present_value(float(annual), float(year), rate) for year in range(1, horizon + 1)
    )


def break_even_discount(
    *,
    first_upfront_cents: int,
    first_annual_cents: int,
    second_upfront_cents: int,
    second_annual_cents: int,
    horizon_years: int,
) -> dict[str, Any]:
    """Discount rate where two options cost the same in present value.

    A capital-heavy option wins when future maintenance is
    valued highly and loses when the discount rate shrinks
    that future; the crossover rate names exactly how much
    policy weight on the future the decision needs. Bisection
    on the present-value difference finds it without assuming
    a closed form, and same-sign ends mean one option wins
    at every rate worth arguing about.
    """
    first_upfront = _cents_count(first_upfront_cents, "first_upfront_cents")
    first_annual = _cents_count(first_annual_cents, "first_annual_cents")
    second_upfront = _cents_count(second_upfront_cents, "second_upfront_cents")
    second_annual = _cents_count(second_annual_cents, "second_annual_cents")
    horizon = require_count(horizon_years, "horizon_years", max_count=200, min_count=1)

    def difference(rate: float) -> float:
        return _option_present_cents(
            first_upfront, first_annual, horizon, rate
        ) - _option_present_cents(second_upfront, second_annual, horizon, rate)

    low, high = 0.0, 0.5
    low_diff, high_diff = difference(low), difference(high)
    if low_diff == 0.0 or high_diff == 0.0 or (low_diff < 0.0) == (high_diff < 0.0):
        verdict = "first_always_cheaper" if low_diff < 0.0 else "second_always_cheaper"
        return {
            "break_even_discount_pct": None,
            "difference_at_zero_cents": round(low_diff),
            "difference_at_fifty_pct_cents": round(high_diff),
            "state": verdict,
        }
    for _ in range(60):
        middle = (low + high) / 2.0
        if (difference(middle) < 0.0) == (low_diff < 0.0):
            low = middle
        else:
            high = middle
    return {
        "break_even_discount_pct": round(100.0 * (low + high) / 2.0, 3),
        "difference_at_zero_cents": round(low_diff),
        "difference_at_fifty_pct_cents": round(high_diff),
        "state": "crossover_within_range",
    }
