"""Replacement value and lifecycle cost estimates.

Unit rates per square metre of deck by structure type are planning
figures, stated in one table so they can be challenged and updated.
Depreciated value scales replacement cost by the health index.
Network totals group span lengths by bridge and structure type in
SQL and join the shared health query, so valuing the network costs
three statements however many bridges it holds.
"""

from __future__ import annotations

import json
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_count,
    require_finite_range,
    state_result,
)

# Planning unit rates, cents per square metre of deck area.
UNIT_RATES_CENTS: dict[str, int] = {
    "beam": 450_000,
    "truss": 650_000,
    "arch": 700_000,
    "cable_stayed": 900_000,
    "suspension": 1_100_000,
    "slab": 380_000,
    "culvert": 250_000,
}
DEFAULT_RATE_CENTS = 500_000
ANNUAL_MAINTENANCE_PCT = 0.8


def _value(
    bridge: dict[str, Any], span_lengths: list[tuple[str, float]], health_index: float
) -> dict[str, Any]:
    width = float(bridge["width_m"])
    if span_lengths:
        value = sum(
            length * width * UNIT_RATES_CENTS.get(structure_type, DEFAULT_RATE_CENTS)
            for structure_type, length in span_lengths
        )
        basis = "spans"
    else:
        value = float(bridge["length_m"]) * width * DEFAULT_RATE_CENTS
        basis = "bridge_length_default_rate"
    return state_result(
        "valued_from_spans" if basis == "spans" else "valued_at_default_rate",
        bridge_id=int(bridge["id"]),
        bridge_code=bridge["code"],
        basis=basis,
        deck_area_m2=round(float(bridge["length_m"]) * width, 2),
        replacement_cents=round(value),
        depreciated_cents=round(value * health_index / 100.0),
        health_index=health_index,
        annual_maintenance_cents=round(value * ANNUAL_MAINTENANCE_PCT / 100.0),
    )


def _spans_by_bridge(
    grouped: list[dict[str, Any]],
) -> dict[int, list[tuple[str, float]]]:
    """Grouped span lengths keyed by bridge, structure types kept apart."""
    spans: dict[int, list[tuple[str, float]]] = {}
    for row in grouped:
        spans.setdefault(int(row["bridge_id"]), []).append(
            (str(row["structure_type"]), float(row["length_m"]))
        )
    return spans


def _sum_fields(values: list[dict[str, Any]], *fields: str) -> dict[str, int]:
    """Network totals for several value fields in one pass."""
    return {field: sum(int(row[field]) for row in values) for field in fields}


def bridge_values(store: Store, bridge_ids: list[int] | None) -> list[dict[str, Any]]:
    """Replacement values for the chosen bridges (network when None)."""
    encoded = json.dumps(bridge_ids) if bridge_ids is not None else None
    bridges = store.fetch_all(
        "SELECT id, code, length_m, width_m FROM bridges "
        "WHERE (? IS NULL OR id IN (SELECT value FROM json_each(?))) "
        "AND (? = 1 OR status != 'retired') ORDER BY code",
        (encoded, encoded, 1 if bridge_ids is not None else 0),
    )
    grouped = store.fetch_all(
        "SELECT bridge_id, structure_type, SUM(length_m) AS length_m FROM spans "
        "WHERE (? IS NULL OR bridge_id IN (SELECT value FROM json_each(?))) "
        "GROUP BY bridge_id, structure_type",
        (encoded, encoded),
    )
    spans_by_bridge = _spans_by_bridge(grouped)
    health = {
        int(row["bridge_id"]): float(row["health_index"])
        for row in reports.health_rows(store, bridge_ids)
    }
    return [
        _value(bridge, spans_by_bridge.get(int(bridge["id"]), []), health[int(bridge["id"])])
        for bridge in bridges
    ]


def replacement_value(store: Store, bridge_id: int) -> dict[str, Any]:
    values = bridge_values(store, [bridge_id])
    if not values:
        raise NotFoundError(f"bridge {bridge_id} not found")
    return values[0]


def network_value(store: Store) -> dict[str, Any]:
    values = bridge_values(store, None)
    return state_result(
        "network_valued" if values else "no_bridges_to_value",
        bridges=len(values),
        **_sum_fields(values, "replacement_cents", "depreciated_cents", "annual_maintenance_cents"),
    )


def lifecycle_cost(
    store: Store, bridge_id: int, *, years: int, discount_pct: float = 3.0
) -> dict[str, Any]:
    """Present value of annual maintenance over a horizon."""
    horizon = require_count(years, "years", max_count=100)
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 20.0)
    value = replacement_value(store, bridge_id)
    annual = int(value["annual_maintenance_cents"])
    rate = discount / 100.0
    present = sum(annual / (1.0 + rate) ** year for year in range(1, horizon + 1))
    return state_result(
        "lifecycle_cost_present_valued",
        bridge_id=bridge_id,
        years=horizon,
        discount_pct=discount,
        annual_maintenance_cents=annual,
        undiscounted_cents=annual * horizon,
        present_value_cents=round(present),
    )


def maintenance_adequacy(
    *,
    replacement_cents: int,
    annual_budget_cents: int,
    backlog_cents: int,
) -> dict[str, Any]:
    """Whether the annual budget covers steady-state upkeep plus backlog.

    Holding condition steady costs the maintenance share of
    replacement value every year; only budget above that
    line retires backlog. A budget below the line is not
    saving money, it is borrowing condition from the stock,
    and the shortfall share states the borrowing rate.
    """
    replacement = require_cents(replacement_cents, "replacement_cents", allow_zero=False)
    budget = require_cents(annual_budget_cents, "annual_budget_cents")
    backlog = require_cents(backlog_cents, "backlog_cents")
    required = round(replacement * ANNUAL_MAINTENANCE_PCT / 100.0)
    surplus = budget - required
    adequacy = budget / required if required else 0.0
    years_to_clear: float | None = None
    if backlog == 0 and surplus >= 0:
        years_to_clear = 0.0
    elif surplus > 0:
        years_to_clear = round(backlog / surplus, 2)
    verdict = first_failure_state(
        (surplus < 0, "budget_below_steady_state_upkeep"),
        (backlog == 0, "upkeep_funded_no_backlog"),
        (surplus == 0, "upkeep_funded_backlog_never_clears"),
        ok_state="surplus_retires_backlog",
    )
    return state_result(
        verdict,
        required_annual_cents=required,
        annual_budget_cents=budget,
        surplus_cents=surplus,
        adequacy_share=round(adequacy, 4),
        backlog_cents=backlog,
        years_to_clear_backlog=years_to_clear,
    )


def renewal_sinking_fund(
    *,
    renewal_cost_cents: int,
    years_until_renewal: int,
    discount_pct: float,
    construction_inflation_pct: float,
    current_annual_deposit_cents: int,
) -> dict[str, Any]:
    """Annual deposit that accumulates to a future renewal bill.

    Bearings, joints, and waterproofing come due in lumps a
    single year's budget cannot absorb, so prudent owners
    drip-feed a sinking fund. The bill inflates at
    construction prices while deposits earn the discount
    rate; only the gap between the two decides whether the
    fund is a savings account or a treadmill. Comparing the
    required deposit with the current one states the
    shortfall while there is still time to close it gently,
    rather than in the year the bearings actually fail.
    """
    cost_today = require_cents(renewal_cost_cents, "renewal_cost_cents", allow_zero=False)
    years = require_count(years_until_renewal, "years_until_renewal", max_count=100)
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 20.0) / 100.0
    inflation = (
        require_finite_range(construction_inflation_pct, "construction_inflation_pct", 0.0, 20.0)
        / 100.0
    )
    current_deposit = require_cents(current_annual_deposit_cents, "current_annual_deposit_cents")
    inflated_bill = cost_today * (1.0 + inflation) ** years
    if discount == 0.0:
        required_deposit = inflated_bill / years
    else:
        required_deposit = inflated_bill * discount / ((1.0 + discount) ** years - 1.0)
    accumulated_at_current = (
        current_deposit * years
        if discount == 0.0
        else current_deposit * ((1.0 + discount) ** years - 1.0) / discount
    )
    coverage = accumulated_at_current / inflated_bill if inflated_bill else 0.0
    verdict = first_failure_state(
        (coverage >= 1.0, "fund_on_track_for_renewal"),
        (coverage >= 0.75, "fund_close_but_short"),
        (inflation > discount, "inflation_outruns_the_fund"),
        ok_state="fund_well_short_of_renewal",
    )
    return state_result(
        verdict,
        inflated_renewal_cents=round(inflated_bill),
        required_annual_deposit_cents=round(required_deposit),
        current_annual_deposit_cents=current_deposit,
        accumulated_at_current_cents=round(accumulated_at_current),
        coverage_share=round(coverage, 4),
    )


def depreciation_gap(
    *,
    replacement_cents: int,
    depreciated_cents: int,
    age_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Condition value against the straight-line age value.

    Accounts depreciate a bridge by the calendar; inspectors
    depreciate it by what they find. Where the condition
    value sits far below the straight-line value, the stock
    is consuming its life faster than the books admit, and
    the gap is the unfunded renewal already incurred. Where
    it sits above, maintenance is buying life the accounts
    have already written off. Either way the comparison
    states whether the balance sheet and the inspection
    report describe the same bridge.
    """
    replacement = require_cents(replacement_cents, "replacement_cents", allow_zero=False)
    depreciated = require_cents(depreciated_cents, "depreciated_cents")
    age = require_finite_range(age_years, "age_years", 0.0, 300.0)
    life = require_finite_range(design_life_years, "design_life_years", 1.0, 300.0)
    remaining_share = max(0.0, 1.0 - age / life)
    straight_line = round(replacement * remaining_share)
    gap = depreciated - straight_line
    gap_share = gap / replacement
    implied_age = life * (1.0 - depreciated / replacement)
    verdict = first_failure_state(
        (gap_share <= -0.15, "condition_well_behind_the_books"),
        (gap_share < -0.05, "condition_behind_the_books"),
        (gap_share >= 0.15, "condition_well_ahead_of_the_books"),
        (gap_share > 0.05, "condition_ahead_of_the_books"),
        ok_state="condition_matches_straight_line",
    )
    return state_result(
        verdict,
        straight_line_cents=straight_line,
        depreciated_cents=depreciated,
        gap_cents=gap,
        gap_share_of_replacement=round(gap_share, 4),
        implied_age_years=round(implied_age, 1),
        age_years=age,
    )


def unit_rate_sensitivity(
    *,
    deck_area_m2: float,
    unit_rate_cents: int,
    rate_uncertainty_share: float,
    default_rate_share_of_network: float,
    annual_budget_cents: int,
) -> dict[str, Any]:
    """How much of the valuation is the rate assumption.

    Replacement value is deck area times a unit rate,
    and the rate is a planning figure with honest
    uncertainty around it. Multiplied over a network,
    a ten percent rate error is a capital programme
    appearing or vanishing on paper, and the bridges
    valued at the default rate — no spans recorded,
    no structure type priced — carry the widest error
    of all while looking identical in the total. The
    sensitivity states the value band the rate
    uncertainty implies and compares its width with
    the annual budget, because an uncertainty wider
    than a year of funding is not a footnote to the
    valuation but a rival to it.
    """
    area = require_finite_range(deck_area_m2, "deck_area_m2", 0.0, 10_000_000.0)
    rate = require_cents(unit_rate_cents, "unit_rate_cents", allow_zero=False)
    uncertainty = require_finite_range(rate_uncertainty_share, "rate_uncertainty_share", 0.0, 2.0)
    default_share = require_finite_range(
        default_rate_share_of_network, "default_rate_share_of_network", 0.0, 1.0
    )
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    value = area * rate
    band = value * uncertainty
    if default_share >= 0.3:
        verdict = "third_of_network_at_default_rate"
    elif band > budget:
        verdict = "rate_uncertainty_wider_than_annual_budget"
    elif uncertainty >= 0.25:
        verdict = "unit_rate_poorly_known"
    else:
        verdict = "valuation_rate_sound"
    return state_result(
        verdict,
        replacement_cents=round(value),
        uncertainty_band_cents=round(band),
        band_share_of_budget=round(band / budget, 4),
        default_rate_share=default_share,
    )


def deferral_cost(
    *,
    repair_now_cents: int,
    deterioration_rate_pct_per_year: float,
    deferral_years: float,
    discount_rate_pct: float,
    interim_inspection_cents_per_year: int,
) -> dict[str, Any]:
    """Price a deferral honestly against repairing now.

    Deferral is usually presented as saving the repair
    cost for a few years, but the defect keeps growing
    at its deterioration rate, interim inspections must
    watch it, and the eventual repair is bigger than
    the one postponed. Discounting credits the deferral
    fairly for money kept longer; what remains after
    that credit is the true price of waiting. Where the
    deferred cost in present terms exceeds repairing
    now, the deferral is borrowing from the structure
    at a rate no treasury would accept, and the
    register should say so in numbers.
    """
    now = require_cents(repair_now_cents, "repair_now_cents", allow_zero=False)
    growth = require_finite_range(
        deterioration_rate_pct_per_year, "deterioration_rate_pct_per_year", 0.0, 100.0
    )
    years = require_finite_range(deferral_years, "deferral_years", 0.0, 100.0)
    discount = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0)
    interim = require_cents(interim_inspection_cents_per_year, "interim_inspection_cents_per_year")
    future_repair = now * (1.0 + growth / 100.0) ** years
    present_future = future_repair / (1.0 + discount / 100.0) ** years
    present_interim = sum(
        interim / (1.0 + discount / 100.0) ** year for year in range(1, int(years) + 1)
    )
    deferred_present = present_future + present_interim
    premium_share = deferred_present / now - 1.0
    if years == 0:
        verdict = "no_deferral_priced"
    elif premium_share >= 0.25:
        verdict = "deferral_costs_a_quarter_more"
    elif premium_share > 0:
        verdict = "deferral_costs_more_than_repair"
    elif premium_share >= -0.05:
        verdict = "deferral_roughly_neutral"
    else:
        verdict = "deferral_genuinely_cheaper"
    return state_result(
        verdict,
        repair_now_cents=now,
        future_repair_cents=round(future_repair),
        deferred_present_cents=round(deferred_present),
        deferral_premium_share=round(premium_share, 4),
    )


def discount_rate_sensitivity(
    *,
    net_present_cents_at_base: int,
    net_present_cents_at_high: int,
    net_present_cents_at_low: int,
    base_discount_rate_pct: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Whether the discount rate chooses the answer.

    Long-horizon bridge economics invert on the
    discount rate: at high rates the future is
    nearly free to ignore, at low rates it
    dominates. When the sign of net present value
    flips across the stated band, the decision is
    a values choice wearing arithmetic, and the
    appraisal should say so.
    """
    base = require_cents(abs(net_present_cents_at_base), "net_present_cents_at_base")
    high = net_present_cents_at_high
    low = net_present_cents_at_low
    rate = require_finite_range(base_discount_rate_pct, "base_discount_rate_pct", 0.0, 100.0)
    horizon = require_finite_range(horizon_years, "horizon_years", 0.0, 1_000.0)
    spread = abs(low - high)
    spread_share = spread / base if base else 0.0
    sign_flip = (high < 0 < low) or (low < 0 < high)
    if sign_flip:
        verdict = "discount_rate_chooses_the_answer"
    elif spread_share >= 1.0:
        verdict = "value_doubles_across_rate_band"
    elif horizon >= 50.0 and rate >= 5.0:
        verdict = "high_rate_erases_long_horizon"
    else:
        verdict = "value_robust_to_discount_rate"
    return state_result(
        verdict,
        spread_cents=spread,
        spread_share_of_base=round(spread_share, 4),
        base_discount_rate_pct=rate,
    )
