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
    require_cents,
    require_count,
    require_finite_range,
    require_nonnegative,
    require_positive,
    require_share,
    require_years,
    verdict_result,
)


def _discount_rate(discount_rate_pct: float) -> float:
    """Discount rate as a share, bounded once for every whole-life screen."""
    return require_nonnegative(discount_rate_pct, "discount_rate_pct", max_value=20.0) / 100.0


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
    rate = _discount_rate(discount_rate_pct)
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
    return verdict_result(
        ok_state="whole_life_cost_stated",
        upfront_cents=upfront,
        maintenance_present_cents=round(maintenance_pv),
        renewal_present_cents=round(renewal_pv),
        renewals=len(renewal_years),
        residual_credit_cents=round(residual_pv),
        net_present_cents=round(total),
        undiscounted_cents=undiscounted,
        equivalent_annual_cents=round(_equivalent_annual_cents(total, horizon, rate)),
    )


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
    return verdict_result(
        (margin < 0.02, "options_indistinguishable"),
        (first_annual < second_annual, "first_option_wins"),
        ok_state="second_option_wins",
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
    return verdict_result(
        ok_state="sensitivity_ranked",
        base_net_present_cents=base,
        swing_share=swing,
        dominant_input=drivers[0]["input"],
        drivers=drivers,
    )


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
        return verdict_result(
            (low_diff < 0.0, "first_always_cheaper"),
            ok_state="second_always_cheaper",
            break_even_discount_pct=None,
            difference_at_zero_cents=round(low_diff),
            difference_at_fifty_pct_cents=round(high_diff),
        )
    for _ in range(60):
        middle = (low + high) / 2.0
        if (difference(middle) < 0.0) == (low_diff < 0.0):
            low = middle
        else:
            high = middle
    return verdict_result(
        ok_state="crossover_within_range",
        break_even_discount_pct=round(100.0 * (low + high) / 2.0, 3),
        difference_at_zero_cents=round(low_diff),
        difference_at_fifty_pct_cents=round(high_diff),
    )


def carbon_priced_life(
    *,
    upfront_cents: int,
    annual_maintenance_cents: int,
    horizon_years: int,
    discount_rate_pct: float,
    embodied_tonnes: float,
    annual_tonnes: float,
    carbon_price_cents_per_tonne: int,
) -> dict[str, Any]:
    """Whole-life cost with carbon priced beside the money.

    An intervention can win on cash and lose once its
    embodied carbon is priced, especially where replacement
    pours new concrete against a repair that keeps the old
    deck working. Pricing upfront tonnes today and annual
    tonnes as they arise, both discounted at the same rate
    as the money, states the carbon share of the decision
    rather than leaving it as an unpriced footnote that
    loses every argument against a priced saving.
    """
    upfront = _cents_count(upfront_cents, "upfront_cents")
    annual = _cents_count(annual_maintenance_cents, "annual_maintenance_cents")
    horizon = require_count(horizon_years, "horizon_years", max_count=200, min_count=1)
    rate = _discount_rate(discount_rate_pct)
    embodied = require_nonnegative(embodied_tonnes, "embodied_tonnes", max_value=1_000_000.0)
    yearly_tonnes = require_nonnegative(annual_tonnes, "annual_tonnes", max_value=100_000.0)
    carbon_price = _cents_count(carbon_price_cents_per_tonne, "carbon_price_cents_per_tonne")
    cash_present = _option_present_cents(upfront, annual, horizon, rate)
    carbon_present = embodied * carbon_price + sum(
        _present_value(yearly_tonnes * carbon_price, float(year), rate)
        for year in range(1, horizon + 1)
    )
    total_present = cash_present + carbon_present
    carbon_share = carbon_present / total_present if total_present else 0.0
    return verdict_result(
        (carbon_share >= 0.25, "carbon_dominates_the_decision"),
        (carbon_share >= 0.1, "carbon_material_to_choice"),
        (carbon_present > 0.0, "carbon_priced_but_minor"),
        ok_state="no_carbon_priced",
        cash_present_cents=round(cash_present),
        carbon_present_cents=round(carbon_present),
        total_present_cents=round(total_present),
        carbon_share=round(carbon_share, 4),
        lifetime_tonnes=round(embodied + yearly_tonnes * horizon, 2),
    )


def residual_value_credit(
    *,
    intervention_cost_cents: int,
    design_life_years: float,
    horizon_years: float,
    discount_rate_pct: float,
    condition_share_at_horizon: float,
) -> dict[str, Any]:
    """Credit for life an intervention still holds at the horizon.

    Whole-life comparisons cut off at an arbitrary horizon,
    and the cut is not neutral: a durable intervention whose
    life runs decades past the horizon is charged its full
    cost and credited only the years inside the window,
    while a short-lived patch that expires exactly at the
    boundary looks efficient by construction. Crediting the
    remaining life, scaled by the condition the asset is
    actually expected to be in and discounted back to today,
    restores the comparison the horizon distorted. The
    credit is capped at the intervention cost because an
    asset cannot be worth more at the horizon than it cost
    to create, and it falls to zero when the life ends
    inside the window, where no correction is owed. Where
    the credit is a large share of cost, the ranking of
    options is mostly a statement about the horizon rather
    than about the engineering, and the decision deserves
    that warning in plain terms.
    """
    cost = _cents_count(intervention_cost_cents, "intervention_cost_cents")
    life = require_positive(design_life_years, "design_life_years", max_value=300.0)
    horizon = require_positive(horizon_years, "horizon_years", max_value=300.0)
    rate = _discount_rate(discount_rate_pct)
    condition = require_share(condition_share_at_horizon, "condition_share_at_horizon")
    remaining_share = max(0.0, (life - horizon) / life)
    undiscounted_credit = cost * remaining_share * condition
    credit = _present_value(undiscounted_credit, horizon, rate)
    credit = min(credit, float(cost))
    credit_share = credit / cost if cost else 0.0
    return verdict_result(
        (remaining_share == 0.0, "life_ends_inside_horizon_no_credit"),
        (credit_share >= 0.3, "ranking_dominated_by_horizon_choice"),
        (credit_share >= 0.1, "residual_credit_material"),
        ok_state="residual_credit_minor",
        remaining_life_share=round(remaining_share, 4),
        undiscounted_credit_cents=round(undiscounted_credit),
        residual_credit_cents=round(credit),
        net_cost_after_credit_cents=round(cost - credit),
        credit_share_of_cost=round(credit_share, 4),
    )


def option_value_waiting(
    *,
    decision_cost_cents: int,
    uncertainty_share: float,
    years_until_information: float,
    deterioration_cost_per_year_cents: int,
    discount_pct: float,
) -> dict[str, Any]:
    """Whether waiting for better information is worth its decay.

    Some decisions improve with a season of monitoring:
    a crack gauge year, a traffic count, a trial repair.
    Waiting buys information at the price of another
    year of deterioration, and the trade is honest only
    when both sides are priced. Uncertainty share states
    how much of the decision cost is genuinely in doubt
    — information cannot save money that was never at
    risk — and discounting keeps the comparison in
    present terms.
    """
    cost = require_cents(decision_cost_cents, "decision_cost_cents", allow_zero=False)
    uncertainty = require_share(uncertainty_share, "uncertainty_share")
    years = require_nonnegative(years_until_information, "years_until_information", max_value=50.0)
    decay = require_cents(deterioration_cost_per_year_cents, "deterioration_cost_per_year_cents")
    discount = require_nonnegative(discount_pct, "discount_pct", max_value=25.0) / 100.0
    information_value = cost * uncertainty / (1.0 + discount) ** years
    waiting_cost = decay * years
    net = information_value - waiting_cost
    return verdict_result(
        (uncertainty < 0.05, "little_uncertainty_waiting_buys_nothing"),
        (net > 0 and years <= 2.0, "wait_for_information_worth_decay"),
        (net > 0, "information_valuable_but_slow"),
        ok_state="decide_now_decay_exceeds_information",
        information_value_cents=round(information_value),
        waiting_cost_cents=round(waiting_cost),
        net_waiting_value_cents=round(net),
    )


def optimism_bias_check(
    *,
    forecast_cost_cents: int,
    reference_class_overrun_share: float,
    contingency_included_share: float,
    forecast_benefit_share_of_cost: float,
    reference_class_benefit_shortfall_share: float,
) -> dict[str, Any]:
    """Whether an appraisal prices its own optimism.

    Reference classes state what similar projects
    actually cost against forecast; an appraisal
    whose contingency is below the class overrun
    has assumed it will beat history without saying
    why. Benefit shortfall applies the same honesty
    to the other side of the ledger.
    """
    cost = require_cents(forecast_cost_cents, "forecast_cost_cents", allow_zero=False)
    overrun = require_finite_range(
        reference_class_overrun_share, "reference_class_overrun_share", 0.0, 10.0
    )
    contingency = require_finite_range(
        contingency_included_share, "contingency_included_share", 0.0, 10.0
    )
    benefit = require_finite_range(
        forecast_benefit_share_of_cost, "forecast_benefit_share_of_cost", 0.0, 100.0
    )
    shortfall = require_finite_range(
        reference_class_benefit_shortfall_share,
        "reference_class_benefit_shortfall_share",
        0.0,
        1.0,
    )
    uplift_needed = max(overrun - contingency, 0.0)
    adjusted_benefit = benefit * (1.0 - shortfall)
    adjusted_cost_share = 1.0 + uplift_needed
    return verdict_result(
        (uplift_needed >= 0.2, "contingency_below_reference_class_history"),
        (adjusted_benefit < adjusted_cost_share, "benefits_below_cost_after_honesty"),
        (contingency >= overrun, "optimism_priced_at_reference_class"),
        ok_state="optimism_partially_priced",
        forecast_cost_cents=cost,
        uplift_still_needed_share=round(uplift_needed, 4),
        adjusted_benefit_share=round(adjusted_benefit, 4),
    )


def maintenance_deferral_cost(
    *,
    repair_now_cents: int,
    deterioration_share_per_year: float,
    defer_years: int,
    discount_rate_pct: float,
) -> dict[str, Any]:
    """Cost of deferring a repair while damage grows.

    Deferred repairs grow with deterioration
    faster than discounting shrinks them.
    Present cost states the penalty for waiting.
    """
    repair = require_cents(repair_now_cents, "repair_now_cents", allow_zero=False)
    growth = require_share(deterioration_share_per_year, "deterioration_share_per_year")
    years = require_years(defer_years, "defer_years")
    rate = _discount_rate(discount_rate_pct)
    future = repair * (1.0 + growth) ** years
    present = future / (1.0 + rate) ** years
    return verdict_result(
        (present > repair * 1.5, "deferral_costly"),
        (present > repair, "deferral_costs_more_than_repair"),
        ok_state="deferral_cheap",
        future_cost_cents=round(future),
        present_cost_cents=round(present),
        deferral_penalty_cents=round(present - repair),
    )


def renewal_timing_value(
    *,
    renewal_cents: int,
    annual_maintenance_cents: int,
    remaining_life_years: int,
    discount_rate_pct: float,
) -> dict[str, Any]:
    """Renew now against maintaining to end of life.

    Renewal resets maintenance; maintaining a
    dying asset burns money yearly. Present
    costs state which path is cheaper.
    """
    renewal = require_cents(renewal_cents, "renewal_cents", allow_zero=False)
    maintenance = require_cents(annual_maintenance_cents, "annual_maintenance_cents")
    years = require_years(remaining_life_years, "remaining_life_years")
    rate = _discount_rate(discount_rate_pct)
    if rate > 0:
        maintain_present = maintenance * (1.0 - (1.0 + rate) ** -years) / rate
    else:
        maintain_present = float(maintenance * years)
    return verdict_result(
        (maintain_present > renewal, "renewal_cheaper_than_maintaining"),
        (maintain_present > renewal * 0.8, "renewal_nearly_justified"),
        ok_state="maintaining_cheaper",
        maintain_present_cents=round(maintain_present),
        renewal_cents=renewal,
    )


def annualised_present_cost(
    *,
    present_cost_cents: int,
    life_years: int,
    discount_rate_pct: float,
) -> dict[str, Any]:
    """Present cost as an equivalent annual charge.

    Options with different lives compare fairly
    as annual charges. Annuity states it.
    """
    present = require_cents(present_cost_cents, "present_cost_cents", allow_zero=False)
    years = require_years(life_years, "life_years")
    rate = _discount_rate(discount_rate_pct)
    annual = present * rate / (1.0 - (1.0 + rate) ** -years) if rate > 0 else present / years
    return verdict_result(
        (years < 10, "short_life_high_annual_charge"),
        ok_state="annual_charge_computed",
        equivalent_annual_cents=round(annual),
        life_years=years,
    )


def sunk_cost_check(
    *,
    sunk_cents: int,
    remaining_cost_cents: int,
    benefit_cents: int,
) -> dict[str, Any]:
    """Remaining cost against benefit, sunk ignored.

    Sunk spend should not justify finishing.
    Remaining against benefit states the
    honest decision.
    """
    sunk = require_cents(sunk_cents, "sunk_cents")
    remaining = require_cents(remaining_cost_cents, "remaining_cost_cents", allow_zero=False)
    benefit = require_cents(benefit_cents, "benefit_cents")
    return verdict_result(
        (remaining > benefit, "remaining_cost_exceeds_benefit"),
        (sunk > remaining * 3, "sunk_cost_dominates_decision"),
        ok_state="finishing_justified",
        benefit_cost_ratio=round(benefit / remaining, 4),
        sunk_share=round(sunk / (sunk + remaining), 4),
    )


def carbon_payback_period(
    *,
    embodied_carbon_t: float,
    annual_saving_t: float,
    life_years: int,
) -> dict[str, Any]:
    """Embodied carbon against annual savings.

    Interventions with carbon payback beyond
    their life never repay. Period states it.
    """
    embodied = require_positive(embodied_carbon_t, "embodied_carbon_t", max_value=1e9)
    saving = require_positive(annual_saving_t, "annual_saving_t", max_value=1e9)
    life = require_years(life_years, "life_years")
    payback = embodied / saving
    return verdict_result(
        (payback > life, "carbon_payback_beyond_life"),
        (payback > life * 0.5, "carbon_payback_slow"),
        ok_state="carbon_payback_prompt",
        payback_years=round(payback, 4),
        lifetime_saving_t=round(saving * life - embodied, 4),
    )


def disruption_cost_comparison(
    *,
    closure_days: int,
    daily_user_cost_cents: int,
    night_work_premium_cents: int,
    night_closure_days: int,
) -> dict[str, Any]:
    """Day closure cost against night working.

    Night premiums buy back user delay.
    Totals state the cheaper disruption.
    """
    days = require_count(closure_days, "closure_days", max_count=36_500)
    daily = require_cents(daily_user_cost_cents, "daily_user_cost_cents")
    premium = require_cents(night_work_premium_cents, "night_work_premium_cents")
    night_days = require_count(night_closure_days, "night_closure_days", max_count=36_500)
    day_total = days * daily
    night_total = premium + night_days * daily // 4
    return verdict_result(
        (night_total < day_total, "night_working_cheaper_overall"),
        (day_total > premium * 3, "user_delay_dominates_cost"),
        ok_state="day_closure_cheaper_overall",
        day_closure_cost_cents=day_total,
        night_working_cost_cents=night_total,
    )
