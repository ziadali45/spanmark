"""Element renewal planning from condition and forecast.

An element is a renewal candidate when its severe share is already
high or the forecast crosses the threshold inside the planning
horizon. Cost uses planning unit rates per element kind.
"""

from __future__ import annotations

from typing import Any

from spanmark import forecast
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_count,
    require_finite_range,
    require_horizon_years,
    require_nonnegative,
    require_population,
    require_positive,
    require_share,
    require_whole,
    verdict_result,
)

# Planning renewal rates, cents per unit of element quantity.
RENEWAL_RATES_CENTS: dict[str, int] = {
    "deck": 180_000,
    "girder": 2_500_000,
    "bearing": 850_000,
    "pier": 4_000_000,
    "abutment": 3_000_000,
    "expansion_joint": 600_000,
    "railing": 45_000,
    "cable": 1_200_000,
    "hanger": 900_000,
    "foundation": 5_000_000,
    "approach_slab": 90_000,
    "drainage": 35_000,
}
DEFAULT_RENEWAL_CENTS = 200_000


def _severe_pct(severe_quantity: float, quantity: float) -> float:
    """Severe share of an element's quantity, as a rounded percent."""
    return round(100.0 * severe_quantity / quantity, 2)


def renewal_candidates(
    store: Store, *, horizon_years: int = 10, threshold_pct: float = 15.0
) -> list[dict[str, Any]]:
    horizon_years = require_horizon_years(horizon_years)
    elements = store.fetch_all(
        """
        SELECT e.*, s.number AS span_number, b.code AS bridge_code,
               b.id AS bridge_id
        FROM elements e
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE b.status != 'retired'
        ORDER BY b.code, s.number, e.kind
        """
    )
    candidates: list[dict[str, Any]] = []
    for element in elements:
        # Project from the row already fetched: re-reading each element
        # through element_forecast would be one query per element for
        # data this query already returned.
        projected = forecast.project_states(
            str(element["kind"]),
            float(element["cs1"]),
            float(element["cs2"]),
            float(element["cs3"]),
            float(element["cs4"]),
            horizon_years,
        )
        quantity = float(element["quantity"])
        forecast_cs4_pct = _severe_pct(projected["cs4"], quantity)
        current_pct = _severe_pct(float(element["cs4"]), quantity)
        if current_pct < threshold_pct and forecast_cs4_pct < threshold_pct:
            continue
        rate = RENEWAL_RATES_CENTS.get(str(element["kind"]), DEFAULT_RENEWAL_CENTS)
        severe_quantity = float(projected["cs3"]) + float(projected["cs4"])
        candidates.append(
            verdict_result(
                ok_state="renewal_candidate",
                element_id=element["id"],
                bridge_code=element["bridge_code"],
                span_number=element["span_number"],
                kind=element["kind"],
                unit=element["unit"],
                current_cs4_pct=current_pct,
                forecast_cs4_pct=forecast_cs4_pct,
                horizon_years=horizon_years,
                estimated_cents=round(severe_quantity * rate),
            )
        )
    candidates.sort(key=lambda row: (-float(row["forecast_cs4_pct"]), str(row["bridge_code"])))
    return candidates


def renewal_programme(
    store: Store, *, horizon_years: int = 10, threshold_pct: float = 15.0
) -> dict[str, Any]:
    candidates = renewal_candidates(store, horizon_years=horizon_years, threshold_pct=threshold_pct)
    by_bridge: dict[str, int] = {}
    for row in candidates:
        by_bridge[str(row["bridge_code"])] = by_bridge.get(str(row["bridge_code"]), 0) + int(
            row["estimated_cents"]
        )
    return verdict_result(
        (bool(candidates), "renewal_candidates_found"),
        ok_state="no_renewal_candidates_in_horizon",
        horizon_years=horizon_years,
        threshold_pct=threshold_pct,
        candidates=len(candidates),
        total_estimated_cents=sum(int(row["estimated_cents"]) for row in candidates),
        by_bridge_cents=by_bridge,
        items=candidates,
    )


def deferral_cost(
    *,
    severe_quantity: float,
    rate_cents_per_unit: int,
    quantity_growth_pct: float,
    cost_escalation_pct: float,
    discount_pct: float,
    defer_years: int,
) -> dict[str, Any]:
    """Present cost of renewing later against renewing now.

    Deferral is not free storage: the severe quantity grows
    as more of the element falls into cs3 and cs4, and unit
    rates escalate, while discounting pulls the other way.
    Comparing present values states which force wins at the
    stated rates instead of letting the budget year decide.
    """
    quantity = require_positive(severe_quantity, "severe_quantity", max_value=1_000_000.0)
    rate = require_cents(rate_cents_per_unit, "rate_cents_per_unit", allow_zero=False)
    growth = require_finite_range(quantity_growth_pct, "quantity_growth_pct", -50.0, 100.0) / 100.0
    escalation = (
        require_finite_range(cost_escalation_pct, "cost_escalation_pct", -20.0, 50.0) / 100.0
    )
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 25.0) / 100.0
    years = require_count(defer_years, "defer_years", max_count=30, min_count=0)
    cost_now = quantity * rate
    deferred_quantity = quantity * (1.0 + growth) ** years
    deferred_rate = rate * (1.0 + escalation) ** years
    deferred_nominal = deferred_quantity * deferred_rate
    deferred_present = deferred_nominal / (1.0 + discount) ** years
    change_share = (deferred_present - cost_now) / cost_now if cost_now else 0.0
    return verdict_result(
        (years == 0, "renewing_now_no_deferral"),
        (change_share > 0.05, "deferral_costs_more_than_it_saves"),
        (change_share < -0.05, "deferral_saves_in_present_value"),
        ok_state="deferral_roughly_neutral",
        cost_now_cents=round(cost_now),
        deferred_quantity=round(deferred_quantity, 2),
        deferred_nominal_cents=round(deferred_nominal),
        deferred_present_cents=round(deferred_present),
        change_share=round(change_share, 4),
    )


def partial_renewal_economics(
    *,
    element_quantity: float,
    severe_share: float,
    full_rate_cents_per_unit: int,
    patch_rate_cents_per_unit: int,
    patch_life_years: float,
    full_life_years: float,
) -> dict[str, Any]:
    """Patch the severe part now, or renew the whole element.

    Patching only the severe quantity looks cheap until its
    shorter life is priced: a patch that lasts a third as
    long must be bought three times, with three mobilisations,
    three traffic arrangements, and three rounds of breakout
    undermining the patch edges. Annualising both options
    over their own lives puts them in the same unit, and the
    break-even severe share states the point where patching
    stops being thrift and becomes repetition. Above that
    share the element is mostly severe anyway, so the
    untouched remainder the patch was preserving barely
    exists; below it, full renewal discards sound material
    whose remaining life had real value. The mobilisation
    count is reported beside the money because each return
    visit is also a closure the network must absorb, and a
    comparison that prices only invoices will always favour
    the option that closes the bridge most often.
    """
    quantity = require_positive(element_quantity, "element_quantity", max_value=1_000_000.0)
    severe = require_share(severe_share, "severe_share")
    patch_years = require_positive(patch_life_years, "patch_life_years", max_value=100.0)
    full_years = require_positive(full_life_years, "full_life_years", max_value=200.0)
    patch_cost = quantity * severe * patch_rate_cents_per_unit
    full_cost = quantity * full_rate_cents_per_unit
    patch_annual = patch_cost / patch_years
    full_annual = full_cost / full_years
    break_even_share = (full_rate_cents_per_unit / full_years) / (
        patch_rate_cents_per_unit / patch_years
    )
    visits_per_full_life = full_years / patch_years
    return verdict_result(
        (severe >= break_even_share, "full_renewal_cheaper_per_year"),
        (severe >= 0.8 * break_even_share, "patching_near_break_even"),
        ok_state="patching_cheaper_per_year",
        patch_cost_cents=round(patch_cost),
        full_cost_cents=round(full_cost),
        patch_annual_cents=round(patch_annual),
        full_annual_cents=round(full_annual),
        break_even_severe_share=round(break_even_share, 4),
        patch_visits_per_full_life=round(visits_per_full_life, 2),
    )


def renewal_bunching(
    *,
    renewals_due_next_five_years_cents: int,
    renewals_due_years_six_to_ten_cents: int,
    annual_budget_cents: int,
    largest_single_renewal_cents: int,
    bridges_due_same_year_max: int,
) -> dict[str, Any]:
    """Whether renewals arrive as a wave the budget cannot ride.

    Renewal need bunches because construction bunched:
    bridges built in one decade expire in one decade.
    Five-year need against five years of budget states
    whether the wave is fundable at all; the largest
    single renewal states whether one structure can
    consume a year alone; same-year count states the
    delivery problem behind the money, because crews
    and closures bunch with the bill. Smoothing a wave
    means renewing some bridges early, which looks
    wasteful bridge by bridge and is the only honest
    response network by network.
    """
    near = require_cents(renewals_due_next_five_years_cents, "renewals_due_next_five_years_cents")
    far = require_cents(renewals_due_years_six_to_ten_cents, "renewals_due_years_six_to_ten_cents")
    budget = require_cents(annual_budget_cents, "annual_budget_cents", allow_zero=False)
    largest = require_cents(largest_single_renewal_cents, "largest_single_renewal_cents")
    same_year = require_whole(
        bridges_due_same_year_max, "bridges_due_same_year_max", max_value=1_000_000.0
    )
    near_years = near / budget
    return verdict_result(
        (near > budget * 5, "five_year_wave_exceeds_five_budgets"),
        (largest > budget, "single_renewal_exceeds_annual_budget"),
        (near_years >= 3.0, "renewal_wave_material_smooth_early"),
        (far > near * 2 and near > 0, "wave_building_beyond_horizon"),
        ok_state="renewals_arrive_evenly",
        near_wave_years_of_budget=round(near_years, 2),
        largest_renewal_share_of_budget=round(largest / budget, 4),
        bridges_due_same_year_max=int(same_year),
    )


def renewal_timing_value(
    *,
    renew_now_cents: int,
    renew_later_cents: int,
    years_deferred: float,
    interim_maintenance_cents_per_year: int,
    risk_cost_cents_per_year: int,
) -> dict[str, Any]:
    """Whether deferring renewal saves or merely postpones.

    Later renewal is cheaper only if the discount
    on the capital beats interim maintenance plus
    the risk carried meanwhile. Pricing all three
    states whether deferral is economics or
    procrastination with a spreadsheet.
    """
    now = require_cents(renew_now_cents, "renew_now_cents", allow_zero=False)
    later = require_cents(renew_later_cents, "renew_later_cents")
    years = require_nonnegative(years_deferred, "years_deferred", max_value=100.0)
    interim = require_cents(
        interim_maintenance_cents_per_year, "interim_maintenance_cents_per_year"
    )
    risk = require_cents(risk_cost_cents_per_year, "risk_cost_cents_per_year")
    carrying = (interim + risk) * years
    deferred_total = later + carrying
    saving = now - deferred_total
    return verdict_result(
        (years == 0, "no_deferral_priced"),
        (saving < 0 and risk > interim, "deferral_carries_risk_not_saving"),
        (saving < 0, "deferral_costs_more_than_renewing"),
        (saving >= now * 0.1, "deferral_genuinely_saves"),
        ok_state="deferral_roughly_neutral",
        carrying_cost_cents=round(carrying),
        deferred_total_cents=round(deferred_total),
        saving_cents=round(saving),
    )


def renewal_rate_adequacy(
    *,
    renewals_per_year: int,
    stock_total: int,
    design_life_years: int,
) -> dict[str, Any]:
    """Renewal rate against steady-state need.

    Steady state renews stock over design
    life each year. Rate against need states
    whether the stock ages or holds.
    """
    renewals = require_population(renewals_per_year, "renewals_per_year")
    stock = require_population(stock_total, "stock_total")
    life = require_count(design_life_years, "design_life_years", max_count=500)
    steady = stock / life
    return verdict_result(
        (renewals < steady * 0.7, "renewal_rate_far_below_steady_state"),
        (renewals < steady, "renewal_rate_below_steady_state"),
        ok_state="renewal_rate_sustains_stock",
        steady_state_per_year=round(steady, 4),
        implied_life_years=round(stock / renewals, 4),
    )


def component_life_extension(
    *,
    extension_cost_cents: int,
    replacement_cents: int,
    years_gained: int,
    design_life_years: int,
) -> dict[str, Any]:
    """Life extension cost against replacement.

    Extension cheaper per year than replacement
    earns its place. Cost per year states it.
    """
    extension = require_cents(extension_cost_cents, "extension_cost_cents", allow_zero=False)
    replacement = require_cents(replacement_cents, "replacement_cents", allow_zero=False)
    gained = require_count(years_gained, "years_gained", max_count=500)
    life = require_count(design_life_years, "design_life_years", max_count=500)
    extension_per_year = extension / gained
    replacement_per_year = replacement / life
    return verdict_result(
        (extension_per_year > replacement_per_year, "extension_dearer_per_year"),
        (extension_per_year > replacement_per_year * 0.8, "extension_marginal"),
        ok_state="extension_good_value",
        extension_per_year_cents=round(extension_per_year),
        replacement_per_year_cents=round(replacement_per_year),
    )


def renewal_funding_gap(
    *,
    renewals_due_cents: int,
    funding_cents: int,
    deferral_penalty_share: float,
) -> dict[str, Any]:
    """Renewals due against funding available.

    Unfunded renewals defer at a penalty.
    Gap and penalty state the cost of the
    shortfall.
    """
    due = require_cents(renewals_due_cents, "renewals_due_cents", allow_zero=False)
    funding = require_cents(funding_cents, "funding_cents")
    penalty = require_share(deferral_penalty_share, "deferral_penalty_share")
    gap = max(due - funding, 0)
    return verdict_result(
        (funding < due * 0.5, "renewals_half_funded"),
        (gap > 0, "renewal_funding_gap"),
        ok_state="renewals_funded",
        gap_cents=gap,
        funded_share=round(funding / due, 4),
        penalty_cents=round(gap * penalty),
    )


def interim_repair_value(
    *,
    interim_cost_cents: int,
    renewal_cents: int,
    years_bought: int,
    renewal_life_years: int,
) -> dict[str, Any]:
    """Interim repair against full renewal.

    Buying years cheaply defers capital.
    Cost per year states the bargain.
    """
    interim = require_cents(interim_cost_cents, "interim_cost_cents", allow_zero=False)
    renewal = require_cents(renewal_cents, "renewal_cents", allow_zero=False)
    bought = require_count(years_bought, "years_bought", max_count=500)
    life = require_count(renewal_life_years, "renewal_life_years", max_count=500)
    interim_per_year = interim / bought
    renewal_per_year = renewal / life
    return verdict_result(
        (interim_per_year > renewal_per_year, "interim_dearer_per_year_than_renewal"),
        (bought < 3, "interim_buys_little_time"),
        ok_state="interim_repair_good_value",
        interim_per_year_cents=round(interim_per_year),
        renewal_per_year_cents=round(renewal_per_year),
    )
