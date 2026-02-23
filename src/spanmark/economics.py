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
import math
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError
from spanmark.store import Store
from spanmark.validation import (
    require_above,
    require_below,
    require_cents,
    require_count,
    require_finite_range,
    require_life_years,
    require_months,
    require_nonnegative,
    require_percent,
    require_population,
    require_positive,
    require_share,
    verdict_result,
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
    return verdict_result(
        (basis == "spans", "valued_from_spans"),
        ok_state="valued_at_default_rate",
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
    return verdict_result(
        (bool(values), "network_valued"),
        ok_state="no_bridges_to_value",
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
    return verdict_result(
        ok_state="lifecycle_cost_present_valued",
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
    return verdict_result(
        (surplus < 0, "budget_below_steady_state_upkeep"),
        (backlog == 0, "upkeep_funded_no_backlog"),
        (surplus == 0, "upkeep_funded_backlog_never_clears"),
        ok_state="surplus_retires_backlog",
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
    return verdict_result(
        (coverage >= 1.0, "fund_on_track_for_renewal"),
        (coverage >= 0.75, "fund_close_but_short"),
        (inflation > discount, "inflation_outruns_the_fund"),
        ok_state="fund_well_short_of_renewal",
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
    return verdict_result(
        (gap_share <= -0.15, "condition_well_behind_the_books"),
        (gap_share < -0.05, "condition_behind_the_books"),
        (gap_share >= 0.15, "condition_well_ahead_of_the_books"),
        (gap_share > 0.05, "condition_ahead_of_the_books"),
        ok_state="condition_matches_straight_line",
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
    return verdict_result(
        (default_share >= 0.3, "third_of_network_at_default_rate"),
        (band > budget, "rate_uncertainty_wider_than_annual_budget"),
        (uncertainty >= 0.25, "unit_rate_poorly_known"),
        ok_state="valuation_rate_sound",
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
    growth = require_percent(deterioration_rate_pct_per_year, "deterioration_rate_pct_per_year")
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
    return verdict_result(
        (years == 0, "no_deferral_priced"),
        (premium_share >= 0.25, "deferral_costs_a_quarter_more"),
        (premium_share > 0, "deferral_costs_more_than_repair"),
        (premium_share >= -0.05, "deferral_roughly_neutral"),
        ok_state="deferral_genuinely_cheaper",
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
    rate = require_percent(base_discount_rate_pct, "base_discount_rate_pct")
    horizon = require_finite_range(horizon_years, "horizon_years", 0.0, 1_000.0)
    spread = abs(low - high)
    spread_share = spread / base if base else 0.0
    sign_flip = (high < 0 < low) or (low < 0 < high)
    return verdict_result(
        (sign_flip, "discount_rate_chooses_the_answer"),
        (spread_share >= 1.0, "value_doubles_across_rate_band"),
        (horizon >= 50.0 and rate >= 5.0, "high_rate_erases_long_horizon"),
        ok_state="value_robust_to_discount_rate",
        spread_cents=spread,
        spread_share_of_base=round(spread_share, 4),
        base_discount_rate_pct=rate,
    )


def residual_value_at_horizon(
    *,
    replacement_cents: int,
    age_years: float,
    design_life_years: float,
    condition_index_pct: float,
    scrap_share: float,
) -> dict[str, Any]:
    """What a bridge is still worth at an appraisal horizon.

    Age alone flatters a neglected structure and insults
    a maintained one, so remaining life is scaled by
    condition before scrap is added back. A bridge past
    design life keeps only its scrap unless condition
    evidence argues the life itself was understated.
    """
    replacement = require_cents(replacement_cents, "replacement_cents")
    age = require_finite_range(age_years, "age_years", 0.0, 500.0)
    life = require_finite_range(design_life_years, "design_life_years", 1.0, 500.0)
    condition = require_percent(condition_index_pct, "condition_index_pct")
    scrap = require_finite_range(scrap_share, "scrap_share", 0.0, 1.0)
    remaining = max(life - age, 0.0)
    service_value = replacement * (remaining / life) * (condition / 100.0)
    scrap_value = replacement * scrap
    residual = round(service_value + scrap_value)
    return verdict_result(
        (age >= life, "past_design_life_scrap_only"),
        (condition < 40.0, "condition_consumes_remaining_life"),
        (remaining / life < 0.2, "little_service_life_left_to_value"),
        ok_state="residual_value_carried_by_service_life",
        remaining_life_years=round(remaining, 2),
        service_value_cents=round(service_value),
        scrap_value_cents=round(scrap_value),
        residual_value_cents=residual,
        residual_share=round(residual / replacement, 4) if replacement else 0.0,
    )


def equivalent_annual_cost(
    *,
    capital_cents: int,
    annual_maintenance_cents: int,
    residual_cents: int,
    discount_rate_pct: float,
    life_years: int,
) -> dict[str, Any]:
    """Capital and upkeep as one comparable annual figure.

    Options with different lives cannot be compared on
    capital alone: a cheap deck renewed twice is not
    cheap. Discounting maintenance and residual, then
    spreading the present cost as an annuity over the
    life, puts short and long options on one line.
    """
    capital = require_cents(capital_cents, "capital_cents")
    maintenance = require_cents(annual_maintenance_cents, "annual_maintenance_cents")
    residual = require_cents(residual_cents, "residual_cents")
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    life = require_life_years(life_years)
    present: float
    if rate == 0.0:
        present = capital + maintenance * life - residual
        annual = present / life
    else:
        annuity_factor = (1.0 - (1.0 + rate) ** -life) / rate
        present = capital + maintenance * annuity_factor - residual / (1.0 + rate) ** life
        annual = present / annuity_factor
    return verdict_result(
        (residual > capital, "residual_exceeds_capital_check_inputs"),
        (maintenance * life > capital, "upkeep_outweighs_capital_over_life"),
        (life < 15, "short_life_annualises_harshly"),
        ok_state="annual_cost_comparable_across_options",
        present_cost_cents=round(present),
        equivalent_annual_cents=round(annual),
        maintenance_share_of_present=round(maintenance * life / present, 4) if present else 0.0,
    )


def cost_overrun_forecast(
    *,
    budget_cents: int,
    spent_cents: int,
    percent_complete: float,
    contingency_cents: int,
) -> dict[str, Any]:
    """Forecast final cost from earned value so far.

    Spending sixty percent of budget to earn fifty
    percent of work is a cost performance index below
    one, and remaining work repriced at that index is
    the honest forecast. Contingency is then judged
    against the forecast overrun, not against hope
    that efficiency recovers unaided.
    """
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    spent = require_cents(spent_cents, "spent_cents")
    complete = require_percent(percent_complete, "percent_complete")
    contingency = require_cents(contingency_cents, "contingency_cents")
    earned = budget * complete / 100.0
    cpi = earned / spent if spent else 1.0
    remaining = budget - earned
    forecast = spent + (remaining / cpi if cpi else remaining)
    overrun = forecast - budget
    return verdict_result(
        (complete >= 100.0, "work_complete_forecast_is_actual"),
        (overrun > contingency, "forecast_overrun_exceeds_contingency"),
        (cpi < 0.9, "cost_efficiency_below_ninety_percent"),
        (overrun > 0, "forecast_overrun_inside_contingency"),
        ok_state="forecast_inside_budget",
        earned_value_cents=round(earned),
        cost_performance_index=round(cpi, 4),
        forecast_final_cents=round(forecast),
        forecast_overrun_cents=round(overrun),
        contingency_remaining_cents=round(contingency - max(overrun, 0.0)),
    )


def whole_life_carbon_cost(
    *,
    embodied_tonnes: float,
    annual_operational_tonnes: float,
    life_years: int,
    carbon_price_cents_per_tonne: int,
    replacement_tonnes: float,
) -> dict[str, Any]:
    """Carbon over a life, priced at a stated rate.

    Embodied carbon is spent on day one; operational
    carbon — detours, lighting, maintenance traffic —
    accrues every year and quietly overtakes it on
    long lives. Pricing both at one stated rate keeps
    the comparison honest and challengeable.
    """
    embodied = require_finite_range(embodied_tonnes, "embodied_tonnes", 0.0, 1e9)
    annual = require_finite_range(annual_operational_tonnes, "annual_operational_tonnes", 0.0, 1e9)
    life = require_life_years(life_years)
    price = require_cents(carbon_price_cents_per_tonne, "carbon_price_cents_per_tonne")
    replacement = require_finite_range(replacement_tonnes, "replacement_tonnes", 0.0, 1e9)
    operational = annual * life
    total = embodied + operational
    return verdict_result(
        (replacement > 0 and embodied > replacement, "embodied_exceeds_replacement_option"),
        (operational > embodied, "operational_carbon_overtakes_embodied"),
        (life < 25, "short_life_embodied_carbon_dominates"),
        ok_state="whole_life_carbon_priced",
        operational_tonnes=round(operational, 2),
        total_tonnes=round(total, 2),
        carbon_cost_cents=round(total * price),
        operational_share=round(operational / total, 4) if total else 0.0,
        tonnes_per_year_of_life=round(total / life, 4),
    )


def inflation_indexation_gap(
    *,
    base_cost_cents: int,
    years: float,
    construction_inflation_pct: float,
    budget_indexation_pct: float,
    contingency_share: float,
) -> dict[str, Any]:
    """Budget indexed one way, costs inflating another.

    Construction inflation outruns general indexation
    for years at a stretch; a budget uprated by the
    smaller number arrives short by the compounded
    difference. The gap against contingency states
    whether prudence covers the drift or the scope
    quietly shrinks to fit.
    """
    base = require_cents(base_cost_cents, "base_cost_cents", allow_zero=False)
    horizon = require_finite_range(years, "years", 0.0, 100.0)
    construction = require_percent(construction_inflation_pct, "construction_inflation_pct")
    indexation = require_percent(budget_indexation_pct, "budget_indexation_pct")
    contingency = require_finite_range(contingency_share, "contingency_share", 0.0, 1.0)
    future_cost = base * (1.0 + construction / 100.0) ** horizon
    indexed_budget = base * (1.0 + indexation / 100.0) ** horizon
    gap = future_cost - indexed_budget
    contingency_cents = indexed_budget * contingency
    return verdict_result(
        (gap > contingency_cents, "indexation_gap_exceeds_contingency"),
        (construction > indexation + 2.0, "construction_inflation_well_above_indexation"),
        (gap > 0, "budget_arrives_short_by_indexation_gap"),
        ok_state="indexation_keeps_pace_with_costs",
        future_cost_cents=round(future_cost),
        indexed_budget_cents=round(indexed_budget),
        gap_cents=round(gap),
        contingency_cents=round(contingency_cents),
        gap_share_of_budget=round(gap / indexed_budget, 4) if indexed_budget else 0.0,
    )


def option_value_of_waiting(
    *,
    cost_now_cents: int,
    benefit_now_cents: int,
    cost_later_cents: int,
    benefit_later_cents: int,
    wait_years: float,
    discount_rate_pct: float,
) -> dict[str, Any]:
    """Invest now against waiting for better information.

    Waiting is an option with a price: benefits forgone
    and costs inflated, against uncertainty resolved.
    Discounting the later option to today and comparing
    net values states whether patience is strategy or
    procrastination wearing a spreadsheet.
    """
    cost_now = require_cents(cost_now_cents, "cost_now_cents")
    benefit_now = require_cents(benefit_now_cents, "benefit_now_cents")
    cost_later = require_cents(cost_later_cents, "cost_later_cents")
    benefit_later = require_cents(benefit_later_cents, "benefit_later_cents")
    wait = require_finite_range(wait_years, "wait_years", 0.0, 100.0)
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    npv_now = benefit_now - cost_now
    npv_later = (benefit_later - cost_later) / (1.0 + rate) ** wait
    option_value = npv_later - npv_now
    return verdict_result(
        (npv_now < 0 and npv_later < 0, "neither_option_pays"),
        (option_value > 0, "waiting_worth_more_than_investing_now"),
        (wait >= 5.0 and option_value <= 0, "long_wait_destroys_value"),
        ok_state="invest_now_beats_waiting",
        npv_now_cents=npv_now,
        npv_later_present_cents=round(npv_later),
        option_value_cents=round(option_value),
    )


def discounted_payback_years(
    *,
    initial_cost_cents: int,
    annual_saving_cents: int,
    discount_rate_pct: float,
    life_years: int,
) -> dict[str, Any]:
    """Payback with the time value of savings priced.

    Simple payback flatters distant savings. Discounting
    stretches the recovery year, and when annual saving
    cannot cover the discount on the outlay the
    investment never pays back at all, however long the
    asset lasts.
    """
    initial = require_cents(initial_cost_cents, "initial_cost_cents", allow_zero=False)
    saving = require_cents(annual_saving_cents, "annual_saving_cents", allow_zero=False)
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    life = require_life_years(life_years)
    simple = initial / saving
    if rate == 0.0:
        discounted = simple
    elif saving <= rate * initial:
        discounted = None
    else:
        discounted = -math.log(1.0 - rate * initial / saving) / math.log(1.0 + rate)
    return verdict_result(
        (discounted is None, "never_pays_back_discounted"),
        (discounted is not None and discounted > life, "payback_beyond_asset_life"),
        (discounted is not None and discounted > life / 2.0, "payback_in_second_half_of_life"),
        ok_state="payback_well_within_life",
        simple_payback_years=round(simple, 2),
        discounted_payback_years=round(discounted, 2) if discounted is not None else None,
    )


def lease_vs_buy(
    *,
    purchase_cents: int,
    annual_lease_cents: int,
    years: int,
    discount_rate_pct: float,
    residual_cents: int,
) -> dict[str, Any]:
    """Present cost of leasing plant against buying it.

    Access plant and inspection rigs tempt lease
    contracts that quietly outcost purchase. Present
    values on one line, with residual credited to
    buying, state which route the money prefers and by
    how much.
    """
    purchase = require_cents(purchase_cents, "purchase_cents", allow_zero=False)
    lease = require_cents(annual_lease_cents, "annual_lease_cents", allow_zero=False)
    term = require_count(years, "years", max_count=500)
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    residual = require_cents(residual_cents, "residual_cents")
    annuity = term if rate == 0.0 else (1.0 - (1.0 + rate) ** -term) / rate
    lease_pv = lease * annuity
    buy_pv = purchase - residual / (1.0 + rate) ** term
    return verdict_result(
        (lease_pv < buy_pv * 0.95, "leasing_clearly_cheaper"),
        (buy_pv < lease_pv * 0.95, "buying_clearly_cheaper"),
        ok_state="lease_and_buy_within_five_percent",
        lease_present_cents=round(lease_pv),
        buy_present_cents=round(buy_pv),
        difference_cents=round(abs(lease_pv - buy_pv)),
    )


def break_even_utilisation(
    *,
    fixed_cost_cents: int,
    price_per_unit_cents: int,
    variable_cost_per_unit_cents: int,
    capacity_units: int,
) -> dict[str, Any]:
    """Utilisation where a toll or service covers its costs.

    Fixed costs spread over contribution per unit state
    the traffic a crossing must carry before it stops
    losing money. Break-even utilisation near capacity
    leaves no room for a quiet year.
    """
    fixed = require_cents(fixed_cost_cents, "fixed_cost_cents", allow_zero=False)
    price = require_cents(price_per_unit_cents, "price_per_unit_cents", allow_zero=False)
    variable = require_cents(variable_cost_per_unit_cents, "variable_cost_per_unit_cents")
    capacity = require_count(capacity_units, "capacity_units", max_count=10_000_000_000)
    require_above(price, "price_per_unit_cents", variable, "variable_cost_per_unit_cents")
    contribution = price - variable
    break_even = fixed / contribution
    utilisation = break_even / capacity
    return verdict_result(
        (utilisation > 1.0, "break_even_beyond_capacity"),
        (utilisation > 0.85, "break_even_leaves_no_quiet_year_room"),
        (utilisation < 0.4, "break_even_comfortably_below_capacity"),
        ok_state="break_even_workable",
        contribution_cents=contribution,
        break_even_units=round(break_even, 2),
        break_even_utilisation_share=round(utilisation, 4),
    )


def price_elasticity_revenue(
    *,
    price_change_share: float,
    demand_change_share: float,
    current_revenue_cents: int,
) -> dict[str, Any]:
    """Revenue effect of a toll change through elasticity.

    Raising a toll does not raise revenue by the same
    share when traffic diverts. Elasticity and the
    combined revenue change state whether the increase
    pays or merely empties the crossing.
    """
    price_change = require_finite_range(price_change_share, "price_change_share", -0.99, 10.0)
    demand_change = require_finite_range(demand_change_share, "demand_change_share", -0.99, 10.0)
    revenue = require_cents(current_revenue_cents, "current_revenue_cents", allow_zero=False)
    require_above(abs(price_change), "price_change_share magnitude", 0.0, "zero")
    elasticity = demand_change / price_change
    revenue_factor = (1.0 + price_change) * (1.0 + demand_change)
    return verdict_result(
        (revenue_factor < 1.0, "price_rise_loses_revenue"),
        (abs(elasticity) >= 1.0, "demand_elastic_to_price"),
        (revenue_factor >= 1.05, "revenue_gain_material"),
        ok_state="revenue_gain_modest",
        elasticity=round(elasticity, 4),
        revenue_change_share=round(revenue_factor - 1.0, 4),
        new_revenue_cents=round(revenue * revenue_factor),
    )


def working_capital_cycle(
    *,
    receivable_days: float,
    inventory_days: float,
    payable_days: float,
    daily_cost_cents: int,
) -> dict[str, Any]:
    """Cash tied up between paying and being paid.

    Contractors fund the gap between wages out and
    certificates in. The cash conversion cycle times
    daily cost states the working capital a programme
    quietly demands before any profit.
    """
    receivables = require_nonnegative(receivable_days, "receivable_days", max_value=3650.0)
    inventory = require_nonnegative(inventory_days, "inventory_days", max_value=3650.0)
    payables = require_nonnegative(payable_days, "payable_days", max_value=3650.0)
    daily = require_cents(daily_cost_cents, "daily_cost_cents", allow_zero=False)
    cycle = receivables + inventory - payables
    tied = cycle * daily
    return verdict_result(
        (cycle > 90, "cash_cycle_over_a_quarter"),
        (cycle < 0, "suppliers_fund_the_programme"),
        (receivables > 60, "receivables_slow"),
        ok_state="working_capital_workable",
        cash_cycle_days=round(cycle, 2),
        capital_tied_cents=round(tied),
    )


def depreciation_tax_shield(
    *,
    asset_cost_cents: int,
    life_years: int,
    tax_rate_share: float,
    discount_rate_pct: float,
) -> dict[str, Any]:
    """Present value of depreciation tax relief.

    Capital allowances return part of an asset's cost
    through the tax line. Straight-line shield present
    value states how much of the sticker price the
    treasury quietly refunds.
    """
    cost = require_cents(asset_cost_cents, "asset_cost_cents", allow_zero=False)
    life = require_life_years(life_years)
    tax = require_share(tax_rate_share, "tax_rate_share")
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    annual_shield = cost / life * tax
    annuity = life if rate == 0.0 else (1.0 - (1.0 + rate) ** -life) / rate
    present = annual_shield * annuity
    return verdict_result(
        (tax == 0, "no_tax_relief_available"),
        (present >= cost * 0.2, "shield_refunds_fifth_of_cost"),
        ok_state="shield_modest_share_of_cost",
        annual_shield_cents=round(annual_shield),
        present_value_cents=round(present),
        share_of_cost=round(present / cost, 4),
    )


def cost_of_delay(
    *,
    daily_user_cost_cents: int,
    delay_days: int,
    escalation_share: float,
    daily_overhead_cents: int,
) -> dict[str, Any]:
    """What each week of delay actually charges.

    Delay costs hide in user time, overhead, and
    escalation compounding quietly. Daily burn stated
    plainly lets acceleration be priced against the
    delay it removes.
    """
    user = require_cents(daily_user_cost_cents, "daily_user_cost_cents")
    days = require_count(delay_days, "delay_days", max_count=100_000, min_count=0)
    escalation = require_share(escalation_share, "escalation_share")
    overhead = require_cents(daily_overhead_cents, "daily_overhead_cents")
    base = (user + overhead) * days
    total = base * (1.0 + escalation)
    return verdict_result(
        (days >= 180, "delay_over_half_a_year"),
        (user > overhead * 3, "user_cost_dominates_delay"),
        (escalation >= 0.1, "escalation_material_share_of_delay"),
        ok_state="delay_cost_workable",
        daily_burn_cents=user + overhead,
        total_delay_cost_cents=round(total),
        escalation_cents=round(total - base),
    )


def tender_spread(
    *,
    lowest_bid_cents: int,
    median_bid_cents: int,
    estimate_cents: int,
    bids: int,
) -> dict[str, Any]:
    """Bid spread against estimate and each other.

    A low bid far under the median is either genius
    or a mistake the contract will pay for. Spread
    shares state which reading the numbers support.
    """
    lowest = require_cents(lowest_bid_cents, "lowest_bid_cents", allow_zero=False)
    median_bid = require_cents(median_bid_cents, "median_bid_cents", allow_zero=False)
    estimate = require_cents(estimate_cents, "estimate_cents", allow_zero=False)
    count = require_count(bids, "bids", max_count=10_000)
    return verdict_result(
        (count < 3, "too_few_bids_to_judge_spread"),
        (lowest < median_bid * 0.8, "low_bid_far_under_median"),
        (lowest > estimate * 1.2, "all_bids_over_estimate"),
        (lowest < estimate * 0.8, "low_bid_far_under_estimate"),
        ok_state="tender_spread_ordinary",
        low_to_median_share=round(lowest / median_bid, 4),
        low_to_estimate_share=round(lowest / estimate, 4),
        median_to_estimate_share=round(median_bid / estimate, 4),
    )


def bid_bond_cost(
    *,
    contract_cents: int,
    bond_share: float,
    duration_months: int,
    annual_premium_share: float,
) -> dict[str, Any]:
    """Performance bond premium over the contract term.

    Bonds price default risk back into the bid.
    Premium against contract value states how much
    of the price is insurance rather than work,
    and whether bonding is straining bidders.
    """
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    share = require_share(bond_share, "bond_share")
    months = require_months(duration_months, "duration_months")
    premium = require_share(annual_premium_share, "annual_premium_share")
    bond = contract * share
    cost = bond * premium * months / 12.0
    return verdict_result(
        (cost >= contract * 0.02, "bond_premium_two_percent_of_contract"),
        (share >= 0.2, "bond_share_high"),
        ok_state="bond_cost_ordinary",
        bond_cents=round(bond),
        premium_cents=round(cost),
        premium_share_of_contract=round(cost / contract, 4),
    )


def retention_carrying_cost(
    *,
    contract_cents: int,
    retention_share: float,
    defects_liability_months: int,
    finance_rate_share: float,
) -> dict[str, Any]:
    """Finance cost of retention held through defects period.

    Retention is an interest-free loan from contractor
    to client, priced into bids at the contractor's
    finance rate. Carrying cost states what the
    protection actually costs the client in price.
    """
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    share = require_share(retention_share, "retention_share")
    months = require_months(defects_liability_months, "defects_liability_months")
    rate = require_share(finance_rate_share, "finance_rate_share")
    retention = contract * share
    cost = retention * rate * months / 12.0
    return verdict_result(
        (share >= 0.1, "retention_share_high"),
        (months >= 36, "long_defects_liability_holding_cash"),
        ok_state="retention_cost_ordinary",
        retention_cents=round(retention),
        carrying_cost_cents=round(cost),
        cost_share_of_contract=round(cost / contract, 4),
    )


def early_payment_discount(
    *,
    invoice_cents: int,
    discount_share: float,
    days_early: int,
    finance_rate_share: float,
) -> dict[str, Any]:
    """Annualised return on paying suppliers early.

    A two percent discount for paying a month
    early is expensive finance in disguise.
    Annualised yield against the finance rate
    states whether treasury should take it.
    """
    invoice = require_cents(invoice_cents, "invoice_cents", allow_zero=False)
    discount = require_share(discount_share, "discount_share")
    days = require_count(days_early, "days_early", max_count=36_500)
    rate = require_share(finance_rate_share, "finance_rate_share")
    require_below(discount, "discount_share", 1.0, "one")
    annualised = discount / (1.0 - discount) * 365.0 / days
    return verdict_result(
        (annualised > rate * 2, "discount_worth_taking"),
        (annualised > rate, "discount_beats_finance_rate"),
        ok_state="keep_cash_discount_not_worth_it",
        discount_cents=round(invoice * discount),
        annualised_yield_share=round(annualised, 4),
    )


def framework_calloff_value(
    *,
    framework_cents: int,
    called_off_cents: int,
    years_elapsed: float,
    years_total: float,
) -> dict[str, Any]:
    """Framework utilisation against elapsed term.

    Frameworks valued on headline size but barely
    called off tie up procurement effort. Call-off
    pace against term states whether the framework
    is a route to market or a filing cabinet.
    """
    framework = require_cents(framework_cents, "framework_cents", allow_zero=False)
    called = require_cents(called_off_cents, "called_off_cents")
    elapsed = require_positive(years_elapsed, "years_elapsed", max_value=100.0)
    total = require_positive(years_total, "years_total", max_value=100.0)
    require_below(elapsed, "years_elapsed", total, "years_total", allow_equal=True)
    utilisation = called / framework
    term_share = elapsed / total
    return verdict_result(
        (utilisation < term_share * 0.5, "calloff_far_behind_term"),
        (utilisation >= 0.9, "framework_nearly_exhausted"),
        ok_state="calloff_pace_workable",
        utilisation_share=round(utilisation, 4),
        term_share=round(term_share, 4),
        remaining_cents=framework - called,
    )


def variation_rate_check(
    *,
    contract_cents: int,
    variations_cents: int,
    variations_count: int,
) -> dict[str, Any]:
    """Variation value and count against contract size.

    Variations are where fixed prices go to die.
    Share and average size state whether change
    control or estimating failed.
    """
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    variations = require_cents(variations_cents, "variations_cents")
    count = require_count(variations_count, "variations_count", max_count=1_000_000, min_count=0)
    share = variations / contract
    return verdict_result(
        (share >= 0.2, "variations_fifth_of_contract"),
        (count >= 50, "variation_count_high"),
        ok_state="variation_rate_workable",
        variation_share=round(share, 4),
        average_variation_cents=round(variations / count) if count else None,
    )


def provisional_sum_drawdown(
    *,
    provisional_cents: int,
    drawn_cents: int,
    work_complete_share: float,
) -> dict[str, Any]:
    """Provisional sum drawdown against progress.

    Provisional sums exhausted early mean the
    unknown was underpriced. Drawdown pace
    against completion states the exposure.
    """
    provisional = require_cents(provisional_cents, "provisional_cents", allow_zero=False)
    drawn = require_cents(drawn_cents, "drawn_cents")
    complete = require_share(work_complete_share, "work_complete_share")
    drawdown = drawn / provisional
    return verdict_result(
        (drawn > provisional, "provisional_sum_overdrawn"),
        (drawdown > complete * 1.5 and complete > 0, "drawdown_far_ahead_of_progress"),
        ok_state="drawdown_in_line",
        drawdown_share=round(drawdown, 4),
        remaining_cents=provisional - drawn,
    )


def daywork_share(
    *,
    daywork_cents: int,
    contract_cents: int,
    daywork_hours: float,
) -> dict[str, Any]:
    """Daywork value share of contract.

    Daywork is work without a price agreed in
    advance; its share states how much of the
    contract escaped competition.
    """
    daywork = require_cents(daywork_cents, "daywork_cents")
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    hours = require_nonnegative(daywork_hours, "daywork_hours", max_value=1e9)
    share = daywork / contract
    return verdict_result(
        (share >= 0.1, "tenth_of_contract_on_daywork"),
        (share >= 0.05, "daywork_share_material"),
        ok_state="daywork_share_small",
        daywork_share=round(share, 4),
        implied_rate_cents_per_hour=round(daywork / hours) if hours else None,
    )


def preliminaries_share(
    *,
    preliminaries_cents: int,
    contract_cents: int,
    duration_months: int,
) -> dict[str, Any]:
    """Preliminaries share and monthly burn.

    Site overheads priced as a lump hide their
    time cost. Share and monthly rate state
    what delay actually charges.
    """
    preliminaries = require_cents(preliminaries_cents, "preliminaries_cents")
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    months = require_months(duration_months, "duration_months")
    share = preliminaries / contract
    return verdict_result(
        (share >= 0.2, "preliminaries_fifth_of_contract"),
        (share >= 0.12, "preliminaries_share_high"),
        ok_state="preliminaries_share_ordinary",
        preliminaries_share=round(share, 4),
        monthly_preliminaries_cents=round(preliminaries / months),
    )


def claim_settlement_ratio(
    *,
    claimed_cents: int,
    settled_cents: int,
    claim_cost_cents: int,
) -> dict[str, Any]:
    """Settled share of claims and their pursuit cost.

    Claims settled for cents on the pound after
    expensive pursuit destroy value twice.
    Recovery net of cost states the truth.
    """
    claimed = require_cents(claimed_cents, "claimed_cents", allow_zero=False)
    settled = require_cents(settled_cents, "settled_cents")
    cost = require_cents(claim_cost_cents, "claim_cost_cents")
    recovery = settled / claimed
    return verdict_result(
        (cost > settled, "pursuit_cost_exceeds_settlement"),
        (recovery < 0.25, "quarter_recovery_on_claims"),
        ok_state="claim_recovery_workable",
        recovery_share=round(recovery, 4),
        net_recovery_cents=settled - cost,
    )


def insurance_deductible_tradeoff(
    *,
    premium_saving_cents: int,
    deductible_increase_cents: int,
    claim_probability_share: float,
) -> dict[str, Any]:
    """Premium saving against expected deductible cost.

    Higher deductibles trade certain premium
    for uncertain retained loss. Expected
    retained cost states whether the trade pays.
    """
    saving = require_cents(premium_saving_cents, "premium_saving_cents")
    increase = require_cents(
        deductible_increase_cents, "deductible_increase_cents", allow_zero=False
    )
    probability = require_share(claim_probability_share, "claim_probability_share")
    expected_retained = probability * increase
    return verdict_result(
        (expected_retained > saving, "deductible_trade_loses_in_expectation"),
        (saving >= expected_retained * 2, "deductible_trade_pays_well"),
        ok_state="deductible_trade_marginal",
        expected_retained_cents=round(expected_retained),
        net_expected_cents=round(saving - expected_retained),
    )


def subcontract_share(
    *,
    subcontract_cents: int,
    contract_cents: int,
    tiers: int,
) -> dict[str, Any]:
    """Subcontracted share and supply chain depth.

    Work subcontracted through tiers loses
    margin and control at each layer. Share
    and depth state the leakage.
    """
    subcontract = require_cents(subcontract_cents, "subcontract_cents")
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    depth = require_count(tiers, "tiers", max_count=100)
    share = subcontract / contract
    return verdict_result(
        (share >= 0.8, "contract_mostly_subcontracted"),
        (depth >= 4, "deep_supply_chain_tiers"),
        ok_state="subcontract_share_workable",
        subcontract_share=round(share, 4),
        retained_share=round(1.0 - share, 4),
    )


def plant_utilisation(
    *,
    plant_hours_available: float,
    plant_hours_used: float,
    hire_rate_cents_per_hour: int,
) -> dict[str, Any]:
    """Owned plant utilisation against hire cost.

    Idle owned plant still depreciates.
    Utilisation and idle cost state whether
    ownership beats hiring.
    """
    available = require_positive(plant_hours_available, "plant_hours_available", max_value=1e9)
    used = require_nonnegative(plant_hours_used, "plant_hours_used", max_value=1e9)
    require_below(used, "plant_hours_used", available, "plant_hours_available", allow_equal=True)
    rate = require_cents(hire_rate_cents_per_hour, "hire_rate_cents_per_hour")
    utilisation = used / available
    return verdict_result(
        (utilisation < 0.4, "plant_mostly_idle"),
        (utilisation >= 0.85, "plant_fully_stretched"),
        ok_state="plant_utilisation_workable",
        utilisation_share=round(utilisation, 4),
        idle_cost_cents=round((available - used) * rate),
    )


def materials_waste_cost(
    *,
    materials_cents: int,
    waste_share: float,
    benchmark_waste_share: float,
) -> dict[str, Any]:
    """Materials waste against benchmark.

    Waste above benchmark is bought material
    thrown away. Excess share and cost state
    the avoidable spend.
    """
    materials = require_cents(materials_cents, "materials_cents", allow_zero=False)
    waste = require_share(waste_share, "waste_share")
    benchmark = require_share(benchmark_waste_share, "benchmark_waste_share")
    excess = waste - benchmark
    return verdict_result(
        (excess >= 0.1, "waste_far_above_benchmark"),
        (excess > 0, "waste_above_benchmark"),
        ok_state="waste_at_or_below_benchmark",
        waste_cost_cents=round(materials * waste),
        excess_waste_cents=round(materials * excess),
    )


def rework_cost_share(
    *,
    rework_cents: int,
    contract_cents: int,
    defects_found: int,
) -> dict[str, Any]:
    """Rework cost share and cost per defect.

    Rework is quality failure priced. Share
    and per-defect cost state whether
    prevention would pay.
    """
    rework = require_cents(rework_cents, "rework_cents")
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    defects = require_population(defects_found, "defects_found")
    share = rework / contract
    return verdict_result(
        (share >= 0.05, "rework_five_percent_of_contract"),
        (share >= 0.02, "rework_material"),
        ok_state="rework_contained",
        rework_share=round(share, 4),
        cost_per_defect_cents=round(rework / defects),
    )


def insurance_premium_rate(
    *,
    premium_cents: int,
    contract_cents: int,
    claims_cents: int,
) -> dict[str, Any]:
    """Premium rate and claims ratio.

    Premiums priced far above claims history
    transfer margin to insurers. Rate and
    ratio state the bargain.
    """
    premium = require_cents(premium_cents, "premium_cents")
    contract = require_cents(contract_cents, "contract_cents", allow_zero=False)
    claims = require_cents(claims_cents, "claims_cents")
    rate = premium / contract
    return verdict_result(
        (rate >= 0.03, "premium_rate_high"),
        (premium > 0 and claims / premium < 0.3, "claims_far_below_premiums"),
        ok_state="premium_rate_ordinary",
        premium_rate=round(rate, 4),
        claims_ratio=round(claims / premium, 4) if premium else None,
    )


def bond_cost_rate(
    *,
    bond_cents: int,
    fee_cents: int,
    duration_months: int,
) -> dict[str, Any]:
    """Performance bond fee rate annualised.

    Bond fees are financing cost in disguise.
    Annualised rate states the true price of
    the guarantee.
    """
    bond = require_cents(bond_cents, "bond_cents", allow_zero=False)
    fee = require_cents(fee_cents, "fee_cents")
    months = require_months(duration_months, "duration_months")
    annual_rate = (fee / bond) * (12.0 / months)
    return verdict_result(
        (annual_rate >= 0.03, "bond_fee_expensive"),
        (annual_rate >= 0.015, "bond_fee_material"),
        ok_state="bond_fee_modest",
        annual_fee_rate=round(annual_rate, 4),
        total_fee_cents=fee,
    )
