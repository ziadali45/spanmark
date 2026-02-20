"""Bridge risk ranking for capital planning.

Risk blends consequence (traffic, lanes, route role via length) with
likelihood signals (health, overdue inspection, rating expiry, open
severe defects). Weights are explicit so a planner can argue with
them; the ranking is a sorting aid, not a safety verdict. Every
signal is gathered set-based in one query plus the shared health
query, so ranking a network costs two statements, not four per
bridge.
"""

from __future__ import annotations

import json
import math
from datetime import date
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_above,
    require_below,
    require_cents,
    require_confidence_z,
    require_count,
    require_days,
    require_finite_range,
    require_fleet,
    require_life_years,
    require_nonnegative,
    require_population,
    require_positive,
    require_share,
    verdict_result,
)

# Overdue inspections, the rating in force, and the latest traffic
# count are correlated subqueries over indexed bridge_id columns; the
# optional id list is one JSON parameter expanded with json_each.
_RISK_SIGNALS_SQL = """
SELECT b.id AS bridge_id, b.code AS bridge_code, b.year_built AS year_built,
       (SELECT COUNT(*) FROM inspections i
        WHERE i.bridge_id = b.id
          AND i.status IN ('scheduled', 'in_progress')
          AND i.due_on < ?) AS overdue_inspections,
       (SELECT r.expires_on FROM load_ratings r
        WHERE r.bridge_id = b.id AND r.effective_on <= ?
        ORDER BY r.effective_on DESC, r.id DESC LIMIT 1) AS rating_expires_on,
       (SELECT t.vehicles_per_day * t.trucks_pct / 100.0
        FROM traffic_counts t
        WHERE t.bridge_id = b.id
        ORDER BY t.counted_on DESC, t.id DESC LIMIT 1) AS trucks_per_day
FROM bridges b
WHERE (? IS NULL OR b.id IN (SELECT value FROM json_each(?)))
  AND (? = 1 OR b.status != 'retired')
ORDER BY b.code
"""


def _band(score: float) -> str:
    """Risk band for a score; thresholds stated once."""
    return "high" if score >= HIGH_BAND_SCORE else "medium" if score >= MEDIUM_BAND_SCORE else "low"


def _score(row: dict[str, Any], health_index: float, day: date) -> dict[str, Any]:
    health_points = round(100.0 - health_index, 2)
    trucks = row["trucks_per_day"]
    traffic_points = min(30.0, float(trucks) / 100.0) if trucks is not None else 0.0
    overdue_points = 15.0 if int(row["overdue_inspections"]) > 0 else 0.0
    expires = row["rating_expires_on"]
    rating_points = 20.0 if expires is None or parse_date(str(expires), "expires_on") < day else 0.0
    age = day.year - int(row["year_built"])
    age_points = min(15.0, max(0, age - 50) * 0.5)
    parts = (health_points, traffic_points, overdue_points, rating_points, age_points)
    score = round(sum(parts), 2)
    band = _band(score)
    return verdict_result(
        ok_state=f"risk_band_{band}",
        bridge_id=int(row["bridge_id"]),
        bridge_code=row["bridge_code"],
        risk_score=score,
        band=band,
        health_points=health_points,
        traffic_points=round(traffic_points, 2),
        overdue_points=overdue_points,
        rating_points=rating_points,
        age_points=age_points,
        age_years=age,
    )


def risk_rows(store: Store, *, as_of: str, bridge_ids: list[int] | None) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of")
    encoded = json.dumps(bridge_ids) if bridge_ids is not None else None
    include_retired = 1 if bridge_ids is not None else 0
    rows = store.fetch_all(
        _RISK_SIGNALS_SQL,
        (day.isoformat(), day.isoformat(), encoded, encoded, include_retired),
    )
    health = {
        int(row["bridge_id"]): float(row["health_index"])
        for row in reports.health_rows(store, bridge_ids)
    }
    return [_score(row, health[int(row["bridge_id"])], day) for row in rows]


def bridge_risk(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    rows = risk_rows(store, as_of=as_of, bridge_ids=[bridge_id])
    if not rows:
        raise NotFoundError(f"bridge {bridge_id} not found")
    return rows[0]


def risk_ranking(store: Store, *, as_of: str, limit: int = 50) -> list[dict[str, Any]]:
    limit = require_fleet(limit, "limit")
    ranked = risk_rows(store, as_of=as_of, bridge_ids=None)
    ranked.sort(key=lambda row: (-float(row["risk_score"]), str(row["bridge_code"])))
    return ranked[:limit]


def risk_bands(store: Store, *, as_of: str) -> dict[str, Any]:
    ranked = risk_rows(store, as_of=as_of, bridge_ids=None)
    bands = {band: sum(row["band"] == band for row in ranked) for band in ("high", "medium", "low")}
    return verdict_result(
        (bool(bands["high"]), "high_band_bridges_present"),
        ok_state="no_high_band_bridges",
        as_of=as_of,
        bridges=len(ranked),
        **bands,
    )


# Exposure weight per risk band: a square metre of high-band
# deck carries the full consequence, medium half, low a
# watching brief. Stated once so concentration arithmetic
# cannot quietly reweight a band.
BAND_EXPOSURE_WEIGHTS = {"high": 1.0, "medium": 0.5, "low": 0.15}


def exposure_concentration(
    *, high_area_m2: float, medium_area_m2: float, low_area_m2: float
) -> dict[str, Any]:
    """How much of the network's risk exposure sits in the high band.

    Band counts flatter a network of small bridges; deck area
    says where the carriageway actually is. Weighting area by
    band and asking what share the high band carries tells a
    planner whether the risk is a short list of big crossings
    or spread thin across the whole stock, and the Herfindahl
    index of the area shares names single-band dominance.
    """
    areas = {
        "high": require_finite_range(high_area_m2, "high_area_m2", 0.0, 1e9),
        "medium": require_finite_range(medium_area_m2, "medium_area_m2", 0.0, 1e9),
        "low": require_finite_range(low_area_m2, "low_area_m2", 0.0, 1e9),
    }
    total_area = sum(areas.values())
    require_above(total_area, "total deck area", 0.0, "zero")
    weighted = {band: areas[band] * BAND_EXPOSURE_WEIGHTS[band] for band in areas}
    total_weighted = sum(weighted.values())
    high_share = weighted["high"] / total_weighted if total_weighted else 0.0
    herfindahl = sum((area / total_area) ** 2 for area in areas.values())
    return verdict_result(
        (high_share >= 0.5, "exposure_concentrated_in_high_band"),
        (herfindahl >= 0.5, "single_band_dominates_area"),
        ok_state="exposure_spread_across_bands",
        total_area_m2=round(total_area, 1),
        weighted_exposure_m2=round(total_weighted, 1),
        high_exposure_share=round(high_share, 4),
        area_herfindahl=round(herfindahl, 4),
    )


# Band thresholds from _score, named so outlook arithmetic
# crosses the same lines the ranking itself draws.
HIGH_BAND_SCORE = 80.0
MEDIUM_BAND_SCORE = 45.0


def band_crossing_outlook(
    *,
    current_score: float,
    annual_drift_points: float,
    rating_expiry_year: int,
    rating_points: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Year a drifting risk score crosses into the high band.

    Health points creep as condition slides, but rating
    expiry lands as a step: a bridge can sit comfortably in
    medium for years and jump a band the winter its rating
    lapses. Scanning drift plus the stated step year names
    the crossing, and whether drift alone or the step did it.
    A negative expiry year means no rating lapses in view.
    """
    score = require_finite_range(current_score, "current_score", 0.0, 200.0)
    drift = require_finite_range(annual_drift_points, "annual_drift_points", -20.0, 20.0)
    expiry = require_count(rating_expiry_year, "rating_expiry_year", max_count=100, min_count=-1)
    step = require_finite_range(rating_points, "rating_points", 0.0, 50.0)
    horizon = require_count(horizon_years, "horizon_years", max_count=100, min_count=0)
    crossing_year: int | None = 0 if score >= HIGH_BAND_SCORE else None
    drift_only_year: int | None = crossing_year
    for year in range(1, horizon + 1):
        drifted = score + drift * year
        stepped = drifted + (step if 0 <= expiry <= year else 0.0)
        if drift_only_year is None and drifted >= HIGH_BAND_SCORE:
            drift_only_year = year
        if crossing_year is None and stepped >= HIGH_BAND_SCORE:
            crossing_year = year
    final_score = score + drift * horizon + (step if 0 <= expiry <= horizon else 0.0)
    return verdict_result(
        (crossing_year == 0, "already_high_band"),
        (
            crossing_year is not None and crossing_year != drift_only_year,
            "rating_step_forces_crossing",
        ),
        (crossing_year is not None, "drift_crosses_within_horizon"),
        ok_state="stays_below_high_band",
        score_at_horizon=round(final_score, 2),
        years_until_high_band=crossing_year,
        drift_only_crossing_year=drift_only_year,
    )


def tail_risk_share(
    *,
    worst_decile_score_sum: float,
    total_score_sum: float,
    worst_bridge_score: float,
    bridges_in_worst_decile: int,
    bridges_total: int,
) -> dict[str, Any]:
    """How much of the network's risk the worst tenth carries.

    A mean risk score describes a network that does not
    exist: nobody drives over the average bridge, and
    failures come from the tail, not the middle. Summing
    the worst decile against the whole stock states whether
    the risk is a short list that a targeted programme can
    retire or a broad condition that only a network-wide
    budget touches. The single worst bridge is reported
    beside the decile because a tail dominated by one
    structure is a different problem from a tail of ten
    merely bad ones — the first wants a project, the second
    wants a programme, and confusing them wastes the
    mobilisation either way. Where the decile carries most
    of the score, the honest headline is the list itself,
    not the network average that dilutes it into comfort.
    """
    decile_sum = require_finite_range(worst_decile_score_sum, "worst_decile_score_sum", 0.0, 1e9)
    total_sum = require_positive(total_score_sum, "total_score_sum", max_value=1e9)
    worst = require_finite_range(worst_bridge_score, "worst_bridge_score", 0.0, 200.0)
    decile_count = require_count(
        bridges_in_worst_decile, "bridges_in_worst_decile", max_count=100_000
    )
    stock = require_fleet(bridges_total, "bridges_total")
    tail_share = decile_sum / total_sum
    worst_share_of_tail = worst / decile_sum if decile_sum else 0.0
    decile_mean = decile_sum / decile_count if decile_count else 0.0
    stock_mean = total_sum / stock if stock else 0.0
    return verdict_result(
        (tail_share >= 0.5, "risk_concentrated_in_worst_decile"),
        (worst_share_of_tail >= 0.5, "single_bridge_dominates_the_tail"),
        (tail_share >= 0.3, "tail_carries_material_share"),
        ok_state="risk_spread_across_stock",
        tail_share_of_score=round(tail_share, 4),
        worst_share_of_tail=round(worst_share_of_tail, 4),
        worst_decile_mean_score=round(decile_mean, 2),
        stock_mean_score=round(stock_mean, 2),
        tail_to_stock_mean_ratio=round(decile_mean / stock_mean, 3) if stock_mean else None,
    )


def score_stability(
    *,
    risk_score: float,
    health_points: float,
    traffic_points: float,
    overdue_points: float,
    rating_points: float,
    age_points: float,
) -> dict[str, Any]:
    """How much of a risk score would survive its own inputs.

    A ranking score blends measured condition with
    administrative signals, and the blend hides which
    kind of attention a bridge needs. Health and age
    points move slowly and only with work or time;
    overdue and rating points vanish the week somebody
    files the paperwork, without a single bolt being
    touched. A bridge high in the ranking on paperwork
    points is an administrative emergency, not a
    structural one, and sending engineers before clerks
    wastes both. The stable share — health, traffic,
    and age over the total — states how much of the
    score is still there after every form is filed,
    and the distance to the next band states whether
    that filing alone would move the bridge out of the
    band the capital plan is arguing about.
    """
    score = require_finite_range(risk_score, "risk_score", 0.0, 200.0)
    health = require_finite_range(health_points, "health_points", 0.0, 100.0)
    traffic = require_finite_range(traffic_points, "traffic_points", 0.0, 30.0)
    overdue = require_finite_range(overdue_points, "overdue_points", 0.0, 15.0)
    rating = require_finite_range(rating_points, "rating_points", 0.0, 20.0)
    age = require_finite_range(age_points, "age_points", 0.0, 15.0)
    stable = health + traffic + age
    paperwork = overdue + rating
    stable_share = stable / score if score else 0.0
    next_band = _band(score)
    band_floor = {"high": HIGH_BAND_SCORE, "medium": MEDIUM_BAND_SCORE, "low": 0.0}[next_band]
    return verdict_result(
        (
            bool(paperwork) and score - paperwork < band_floor,
            "band_held_by_paperwork_points",
        ),
        (stable_share >= 0.8, "score_mostly_structural"),
        (paperwork >= stable, "score_mostly_administrative"),
        ok_state="score_mixed_stable_and_paperwork",
        band=next_band,
        stable_points=round(stable, 2),
        paperwork_points=round(paperwork, 2),
        stable_share=round(stable_share, 4),
        score_after_paperwork=round(score - paperwork, 2),
    )


def risk_register_age(
    *,
    bridges_scored: int,
    bridges_total: int,
    median_score_age_days: float,
    scores_before_last_inspection_share: float,
    high_risk_bridges: int,
    high_risk_with_plan_share: float,
) -> dict[str, Any]:
    """Whether risk scores are current enough to rank by.

    A risk score computed before the last inspection
    ranks bridges by what they were, and a programme
    built on stale scores spends on yesterday's dangers
    while today's queue unranked. Coverage states how
    much of the network the ranking even sees; plan
    coverage for high-risk bridges states whether the
    ranking changed anything, because a risk register
    whose top entries have no plan is a list of worries,
    not a management tool.
    """
    scored = require_finite_range(float(bridges_scored), "bridges_scored", 0.0, 1_000_000.0)
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    median = require_finite_range(median_score_age_days, "median_score_age_days", 0.0, 100_000.0)
    stale = require_share(
        scores_before_last_inspection_share, "scores_before_last_inspection_share"
    )
    high = require_finite_range(float(high_risk_bridges), "high_risk_bridges", 0.0, 1_000_000.0)
    planned = require_share(high_risk_with_plan_share, "high_risk_with_plan_share")
    coverage = scored / total
    return verdict_result(
        (high > 0 and planned < 0.5, "high_risk_bridges_without_plans"),
        (stale >= 0.4, "scores_predate_last_inspection"),
        (coverage < 0.8, "fifth_of_network_unscored"),
        (median > 365.0, "median_score_over_a_year_old"),
        ok_state="risk_register_current",
        scored_coverage_share=round(coverage, 4),
        median_score_age_days=median,
        stale_score_share=stale,
        high_risk_with_plan_share=planned,
    )


def risk_appetite_gap(
    *,
    bridges_above_tolerable_risk: int,
    bridges_total: int,
    years_above_tolerance_median: float,
    funded_risk_reduction_share: float,
    tolerance_breaches_reported_share: float,
) -> dict[str, Any]:
    """Distance between stated risk appetite and lived risk.

    Every owner states a tolerable risk; the register
    states how many bridges sit above it, for how
    long, and whether the reduction is funded. A
    tolerance breached for years without funding is
    not a tolerance but a decoration, and breaches
    unreported to the board mean the decoration is
    also a secret. The gap, not the appetite
    statement, is the governance fact.
    """
    above = require_finite_range(
        float(bridges_above_tolerable_risk), "bridges_above_tolerable_risk", 0.0, 1_000_000.0
    )
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    years = require_finite_range(
        years_above_tolerance_median, "years_above_tolerance_median", 0.0, 1_000.0
    )
    funded = require_share(funded_risk_reduction_share, "funded_risk_reduction_share")
    reported = require_share(tolerance_breaches_reported_share, "tolerance_breaches_reported_share")
    above_share = above / total
    return verdict_result(
        (above > 0 and reported < 0.5, "tolerance_breaches_unreported"),
        (
            above > 0 and years >= 3.0 and funded < 0.5,
            "tolerance_decoration_unfunded_breach",
        ),
        (above_share >= 0.1, "tenth_of_network_above_tolerance"),
        (above == 0, "network_within_stated_appetite"),
        ok_state="breaches_funded_and_reported",
        above_tolerance_share=round(above_share, 4),
        median_years_above=years,
        funded_reduction_share=funded,
    )


def correlated_risk_portfolio(
    *,
    risk_count: int,
    mean_loss_cents: int,
    loss_std_cents: int,
    correlation_share: float,
    confidence_pct: int,
    reserve_cents: int,
) -> dict[str, Any]:
    """Reserve for losses that arrive together, not alone.

    Independent risks diversify: four equal risks have
    twice one risk's spread, not four times. Flood,
    freeze, and a single contractor's failure correlate
    the register, and correlation hands the diversification
    back. The reserve is therefore priced from the
    correlated spread, with the benefit still remaining
    stated so nobody spends it twice.
    """
    count = require_population(risk_count, "risk_count")
    mean = require_cents(mean_loss_cents, "mean_loss_cents")
    std = require_cents(loss_std_cents, "loss_std_cents")
    correlation = require_share(correlation_share, "correlation_share")
    confidence_z = require_confidence_z(confidence_pct)
    reserve = require_cents(reserve_cents, "reserve_cents")
    total_mean = count * mean
    total_std = std * math.sqrt(count + count * (count - 1) * correlation)
    required = round(total_mean + confidence_z * total_std)
    perfect_std = count * std
    return verdict_result(
        (correlation >= 0.75, "risks_move_together_diversification_gone"),
        (reserve < total_mean, "reserve_below_expected_loss"),
        (reserve < required, "reserve_below_correlated_requirement"),
        ok_state="reserve_covers_correlated_losses",
        expected_loss_cents=total_mean,
        correlated_std_cents=round(total_std),
        required_reserve_cents=required,
        reserve_gap_cents=reserve - required,
        diversification_benefit_cents=round(perfect_std - total_std),
    )


def risk_reserve_drawdown(
    *,
    reserve_cents: int,
    expected_loss_cents: int,
    shock_loss_cents: int,
    shock_year: int,
    replenishment_cents: int,
    horizon_years: int,
) -> dict[str, Any]:
    """Walk a risk reserve through a stated shock year.

    A reserve adequate on average can still empty in the
    year the flood and the bearing failures coincide.
    The walk charges expected losses in ordinary years,
    the shock in its year, and replenishment every year,
    so the minimum balance — not the ending one — states
    whether the reserve survives its own story.
    """
    balance = require_cents(reserve_cents, "reserve_cents")
    expected = require_cents(expected_loss_cents, "expected_loss_cents")
    shock = require_cents(shock_loss_cents, "shock_loss_cents")
    shock_at = require_count(shock_year, "shock_year", max_count=100)
    replenishment = require_cents(replenishment_cents, "replenishment_cents")
    horizon = require_count(horizon_years, "horizon_years", max_count=100)
    require_below(shock_at, "shock_year", horizon, "horizon_years", allow_equal=True)
    rows: list[dict[str, Any]] = []
    minimum = balance
    depleted_year: int | None = None
    for year in range(1, horizon + 1):
        loss = shock if year == shock_at else expected
        balance += replenishment - loss
        minimum = min(minimum, balance)
        if balance < 0 and depleted_year is None:
            depleted_year = year
        rows.append({"year": year, "loss_cents": loss, "balance_cents": balance})
    return verdict_result(
        (depleted_year is not None, "reserve_depleted_in_shock_story"),
        (shock > reserve_cents // 2, "single_shock_takes_half_the_reserve"),
        (balance < reserve_cents, "reserve_ends_below_where_it_started"),
        ok_state="reserve_survives_the_shock_story",
        minimum_balance_cents=minimum,
        ending_balance_cents=balance,
        depleted_year=depleted_year,
        years=rows,
    )


def competing_hazard_share(
    *,
    flood_annual_share: float,
    seismic_annual_share: float,
    deterioration_annual_share: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Combined annual hazard when perils compete.

    Flood, earthquake, and deterioration do not queue
    politely: the bridge fails to whichever arrives
    first, so combined probability is one minus the
    chance all three miss. Adding the three rates
    double-counts the years they coincide and overstates
    the hazard exactly where it is already worst.
    """
    flood = require_share(flood_annual_share, "flood_annual_share")
    seismic = require_share(seismic_annual_share, "seismic_annual_share")
    deterioration = require_share(deterioration_annual_share, "deterioration_annual_share")
    horizon = require_count(horizon_years, "horizon_years", max_count=500)
    combined = 1.0 - (1.0 - flood) * (1.0 - seismic) * (1.0 - deterioration)
    naive_sum = flood + seismic + deterioration
    horizon_share = 1.0 - (1.0 - combined) ** horizon
    dominant = max(
        ("flood", flood), ("seismic", seismic), ("deterioration", deterioration), key=lambda p: p[1]
    )[0]
    return verdict_result(
        (combined >= 0.1, "combined_annual_hazard_above_a_tenth"),
        (horizon_share >= 0.5, "more_likely_than_not_inside_horizon"),
        (naive_sum - combined >= 0.05, "overlap_material_do_not_add_rates"),
        ok_state="combined_hazard_workable",
        combined_annual_share=round(combined, 4),
        naive_sum_share=round(naive_sum, 4),
        horizon_probability_share=round(horizon_share, 4),
        dominant_hazard=dominant,
    )


def mitigation_payback(
    *,
    mitigation_cost_cents: int,
    annual_risk_reduction_cents: int,
    discount_rate_pct: float,
    life_years: int,
) -> dict[str, Any]:
    """Whether a mitigation earns its cost back in risk.

    Scour protection, restrainers, and fenders buy
    expected-loss reduction by the year. Discounting
    that stream over the mitigation life and dividing
    by cost states the benefit ratio; simple payback
    states how long the money is exposed before the
    risk reduction has repaid it.
    """
    cost = require_cents(mitigation_cost_cents, "mitigation_cost_cents", allow_zero=False)
    annual = require_cents(annual_risk_reduction_cents, "annual_risk_reduction_cents")
    rate = require_finite_range(discount_rate_pct, "discount_rate_pct", 0.0, 50.0) / 100.0
    life = require_life_years(life_years)
    benefit = annual * life if rate == 0.0 else annual * (1.0 - (1.0 + rate) ** -life) / rate
    ratio = benefit / cost
    payback = cost / annual if annual else None
    return verdict_result(
        (annual == 0, "mitigation_reduces_no_priced_risk"),
        (ratio < 1.0, "risk_reduction_does_not_repay_cost"),
        (payback is not None and payback > life, "payback_beyond_mitigation_life"),
        (ratio >= 2.0, "risk_reduction_repays_cost_twice"),
        ok_state="mitigation_pays_back_inside_life",
        present_benefit_cents=round(benefit),
        benefit_cost_ratio=round(ratio, 4),
        payback_years=round(payback, 2) if payback is not None else None,
        net_benefit_cents=round(benefit - cost),
    )


def expected_shortfall_tail(
    *,
    value_at_risk_cents: int,
    tail_mean_cents: int,
    tail_probability_share: float,
    reserve_cents: int,
) -> dict[str, Any]:
    """Average loss in the tail, not just its threshold.

    Value at risk states the loss that is exceeded with
    stated probability and says nothing about how bad
    beyond it gets. Expected shortfall averages the
    tail itself, so a reserve set to VaR can be judged
    against the losses it will actually meet there.
    """
    var = require_cents(value_at_risk_cents, "value_at_risk_cents")
    tail_mean = require_cents(tail_mean_cents, "tail_mean_cents")
    probability = require_share(tail_probability_share, "tail_probability_share")
    reserve = require_cents(reserve_cents, "reserve_cents")
    excess = tail_mean - var
    return verdict_result(
        (tail_mean < var, "tail_mean_below_var_check_inputs"),
        (reserve < var, "reserve_below_value_at_risk"),
        (reserve < tail_mean, "reserve_covers_var_not_the_tail"),
        (excess > var, "tail_excess_exceeds_var_itself"),
        ok_state="reserve_covers_expected_shortfall",
        expected_shortfall_cents=tail_mean,
        tail_excess_over_var_cents=excess,
        reserve_gap_to_tail_cents=reserve - tail_mean,
        annual_tail_expectation_cents=round(probability * tail_mean),
    )


def risk_transfer_insurance(
    *,
    premium_cents: int,
    loss_probability_share: float,
    severity_cents: int,
    deductible_cents: int,
    limit_cents: int,
) -> dict[str, Any]:
    """Insurance priced against retaining the risk.

    Premium buys the layer between deductible and
    limit; losses below the deductible and above the
    limit stay home. Expected retained loss plus
    premium against expected uninsured loss states
    whether transfer is value or merely comfort, and
    the worst retained case states what comfort costs.
    """
    premium = require_cents(premium_cents, "premium_cents")
    probability = require_share(loss_probability_share, "loss_probability_share")
    severity = require_cents(severity_cents, "severity_cents")
    deductible = require_cents(deductible_cents, "deductible_cents")
    limit = require_cents(limit_cents, "limit_cents")
    retained_per_loss = min(deductible, severity) + max(severity - deductible - limit, 0)
    expected_retained = probability * retained_per_loss
    insured_total = premium + expected_retained
    uninsured = probability * severity
    return verdict_result(
        (limit == 0, "policy_limit_zero_transfers_nothing"),
        (severity > deductible + limit, "severity_breaches_policy_limit"),
        (insured_total > uninsured, "transfer_costs_more_than_retaining_in_expectation"),
        ok_state="risk_transfer_pays_in_expectation",
        retained_per_loss_cents=retained_per_loss,
        expected_retained_cents=round(expected_retained),
        insured_expected_total_cents=round(insured_total),
        uninsured_expected_cents=round(uninsured),
        worst_retained_cents=premium + retained_per_loss,
    )


def joint_exceedance_probability(
    *,
    first_probability_share: float,
    second_probability_share: float,
    correlation_share: float,
    horizon_years: int,
) -> dict[str, Any]:
    """Chance two hazards exceed together, correlation priced.

    Independent multiplication understates joint
    exceedance when flood and scour, or freeze and
    overload, travel together. The correlation term
    lifts the joint chance toward the smaller marginal,
    which is the ceiling independence arguments forget.
    """
    first = require_share(first_probability_share, "first_probability_share")
    second = require_share(second_probability_share, "second_probability_share")
    correlation = require_finite_range(correlation_share, "correlation_share", -1.0, 1.0)
    horizon = require_count(horizon_years, "horizon_years", max_count=500)
    independent = first * second
    joint = independent + correlation * math.sqrt(first * (1.0 - first) * second * (1.0 - second))
    joint = min(max(joint, 0.0), min(first, second))
    horizon_joint = 1.0 - (1.0 - joint) ** horizon
    return verdict_result(
        (correlation >= 0.7, "hazards_move_together_joint_risk_high"),
        (horizon_joint >= 0.5, "joint_exceedance_more_likely_than_not_in_horizon"),
        (joint >= independent * 2.0 and independent > 0, "correlation_doubles_joint_chance"),
        ok_state="joint_exceedance_workable",
        joint_annual_share=round(joint, 4),
        independent_share=round(independent, 4),
        horizon_joint_share=round(horizon_joint, 4),
    )


def risk_reduction_value(
    *,
    intervention_cost_cents: int,
    probability_before_share: float,
    probability_after_share: float,
    severity_cents: int,
    life_years: int,
) -> dict[str, Any]:
    """Expected loss bought down per unit of spend.

    Interventions compete on probability reduction
    times severity over life, not on how alarming the
    hazard sounds. Benefit against cost, and cost per
    probability point, rank scour protection against
    restrainers on one line.
    """
    cost = require_cents(intervention_cost_cents, "intervention_cost_cents", allow_zero=False)
    before = require_share(probability_before_share, "probability_before_share")
    after = require_share(probability_after_share, "probability_after_share")
    severity = require_cents(severity_cents, "severity_cents")
    life = require_life_years(life_years)
    reduction = before - after
    annual_benefit = reduction * severity
    lifetime_benefit = annual_benefit * life
    return verdict_result(
        (reduction <= 0, "intervention_does_not_reduce_probability"),
        (lifetime_benefit < cost, "risk_bought_down_worth_less_than_cost"),
        (lifetime_benefit >= cost * 2, "risk_bought_down_worth_twice_cost"),
        ok_state="risk_reduction_pays",
        annual_benefit_cents=round(annual_benefit),
        lifetime_benefit_cents=round(lifetime_benefit),
        benefit_cost_ratio=round(lifetime_benefit / cost, 4),
        cost_per_probability_point_cents=(
            round(cost / (reduction * 100.0)) if reduction > 0 else None
        ),
    )


def probable_maximum_loss(
    *,
    return_period_years: int,
    severity_cents: int,
    deductible_cents: int,
    limit_cents: int,
) -> dict[str, Any]:
    """Retained loss at a stated return period.

    Probable maximum loss only means something with
    its return period attached. Annual exceedance,
    retained share after deductible and limit, and
    expected retained loss state what the balance
    sheet actually carries.
    """
    period = require_fleet(return_period_years, "return_period_years")
    severity = require_cents(severity_cents, "severity_cents")
    deductible = require_cents(deductible_cents, "deductible_cents")
    limit = require_cents(limit_cents, "limit_cents")
    exceedance = 1.0 / period
    insured = min(max(severity - deductible, 0), limit)
    retained = severity - insured
    return verdict_result(
        (retained >= severity * 0.5, "half_the_loss_retained_after_cover"),
        (deductible >= severity, "deductible_swallows_the_whole_loss"),
        (exceedance >= 0.1, "loss_expected_within_a_decade"),
        ok_state="retained_loss_workable",
        annual_exceedance_share=round(exceedance, 4),
        insured_cents=insured,
        retained_cents=retained,
        expected_annual_retained_cents=round(retained * exceedance),
    )


def diversification_benefit(
    *,
    standalone_risk_cents: int,
    portfolio_risk_cents: int,
    largest_single_cents: int,
) -> dict[str, Any]:
    """Capital saved because risks do not all fire together.

    Summing standalone risks overstates the portfolio
    when hazards are imperfectly correlated. The
    benefit share and the largest single share state
    whether diversification is real or one risk wearing
    a portfolio costume.
    """
    standalone = require_cents(standalone_risk_cents, "standalone_risk_cents", allow_zero=False)
    portfolio = require_cents(portfolio_risk_cents, "portfolio_risk_cents", allow_zero=False)
    largest = require_cents(largest_single_cents, "largest_single_cents")
    benefit = standalone - portfolio
    return verdict_result(
        (portfolio >= standalone, "no_diversification_benefit_at_all"),
        (largest >= portfolio * 0.8, "one_risk_dominates_the_portfolio"),
        (benefit >= standalone * 0.4, "diversification_saves_over_forty_percent"),
        ok_state="diversification_benefit_moderate",
        benefit_cents=benefit,
        benefit_share=round(benefit / standalone, 4),
        largest_share_of_portfolio=round(largest / portfolio, 4),
    )


def scenario_weighted_loss(
    *,
    mild_probability_share: float,
    severe_probability_share: float,
    mild_loss_cents: int,
    severe_loss_cents: int,
    extreme_loss_cents: int,
) -> dict[str, Any]:
    """Expected loss across mild, severe, extreme scenarios.

    Single-scenario planning either panics or sleeps.
    Probability-weighted loss, with the extreme share
    of expectation stated, shows whether the average
    is carried by rare ruin or routine damage.
    """
    mild_p = require_share(mild_probability_share, "mild_probability_share")
    severe_p = require_share(severe_probability_share, "severe_probability_share")
    require_below(mild_p + severe_p, "scenario probabilities", 1.0, "one", allow_equal=True)
    extreme_p = 1.0 - mild_p - severe_p
    mild = require_cents(mild_loss_cents, "mild_loss_cents")
    severe = require_cents(severe_loss_cents, "severe_loss_cents")
    extreme = require_cents(extreme_loss_cents, "extreme_loss_cents")
    expected = mild_p * mild + severe_p * severe + extreme_p * extreme
    extreme_share = extreme_p * extreme / expected if expected else 0.0
    return verdict_result(
        (extreme_share >= 0.5, "expectation_carried_by_extreme_scenario"),
        (extreme_p >= 0.1, "extreme_scenario_not_rare"),
        ok_state="scenario_mix_workable",
        extreme_probability_share=round(extreme_p, 4),
        expected_loss_cents=round(expected),
        extreme_share_of_expectation=round(extreme_share, 4),
    )


def insurance_layer_price(
    *,
    attachment_cents: int,
    limit_cents: int,
    annual_probability_share: float,
    mean_excess_cents: int,
    loading_share: float,
) -> dict[str, Any]:
    """Pure and loaded premium for an excess layer.

    A layer attaching above the deductible pays only
    in bad years, so its price is probability times
    mean layer loss, loaded for capital. Rate on line
    states the same price in the market's units.
    """
    attachment = require_cents(attachment_cents, "attachment_cents")
    limit = require_cents(limit_cents, "limit_cents", allow_zero=False)
    probability = require_share(annual_probability_share, "annual_probability_share")
    mean_excess = require_cents(mean_excess_cents, "mean_excess_cents")
    loading = require_share(loading_share, "loading_share")
    layer_loss = min(mean_excess, limit)
    pure = probability * layer_loss
    loaded = pure * (1.0 + loading)
    return verdict_result(
        (mean_excess > limit, "mean_loss_burns_through_layer"),
        (loaded / limit >= 0.1, "rate_on_line_in_double_digits"),
        (probability >= 0.2, "layer_expected_to_pay_often"),
        ok_state="layer_pricing_workable",
        pure_premium_cents=round(pure),
        loaded_premium_cents=round(loaded),
        rate_on_line_share=round(loaded / limit, 4),
        attachment_cents=attachment,
    )


def risk_appetite_utilisation(
    *,
    appetite_limit_cents: int,
    current_exposure_cents: int,
    planned_exposure_cents: int,
) -> dict[str, Any]:
    """Exposure against the board's stated appetite.

    Risk appetite only governs when utilisation is
    measured before new exposure is added. Headroom
    after the planned addition states whether the
    decision fits the mandate or needs a new one.
    """
    limit = require_cents(appetite_limit_cents, "appetite_limit_cents", allow_zero=False)
    current = require_cents(current_exposure_cents, "current_exposure_cents")
    planned = require_cents(planned_exposure_cents, "planned_exposure_cents")
    total = current + planned
    utilisation = total / limit
    return verdict_result(
        (total > limit, "planned_exposure_breaches_appetite"),
        (utilisation > 0.9, "appetite_almost_fully_used"),
        (utilisation < 0.5, "appetite_half_unused"),
        ok_state="exposure_within_appetite",
        utilisation_share=round(utilisation, 4),
        headroom_cents=limit - total,
    )


def bow_tie_barrier_effect(
    *,
    initiating_probability_share: float,
    barrier_failure_share: float,
    consequence_cents: int,
    barriers: int,
) -> dict[str, Any]:
    """Residual risk after independent barriers.

    Bow-tie diagrams flatter barriers drawn in series.
    Multiplying failure shares states the residual
    only if independence holds; barrier count beside
    it warns where common cause would break the maths.
    """
    probability = require_share(initiating_probability_share, "initiating_probability_share")
    failure = require_share(barrier_failure_share, "barrier_failure_share")
    consequence = require_cents(consequence_cents, "consequence_cents")
    count = require_count(barriers, "barriers", max_count=100)
    residual_probability = probability * failure**count
    expected = residual_probability * consequence
    return verdict_result(
        (count == 0, "no_barriers_between_threat_and_consequence"),
        (failure >= 0.5, "barriers_fail_as_often_as_they_hold"),
        (residual_probability >= 0.01, "residual_probability_still_material"),
        ok_state="residual_risk_workable",
        residual_probability_share=round(residual_probability, 6),
        expected_loss_cents=round(expected),
        risk_reduction_factor=round(1.0 / failure**count, 2) if failure else None,
    )


def risk_velocity(
    *,
    impact_cents: int,
    onset_days: int,
    response_days: int,
) -> dict[str, Any]:
    """How fast a risk lands against response speed.

    A large slow risk is manageable; a moderate fast
    one is not, because mitigation arrives after the
    damage. Onset against response states whether
    the contingency plan can physically keep up.
    """
    impact = require_cents(impact_cents, "impact_cents", allow_zero=False)
    onset = require_days(onset_days, "onset_days")
    response = require_days(response_days, "response_days")
    return verdict_result(
        (response > onset * 2, "response_far_slower_than_onset"),
        (response > onset, "response_slower_than_onset"),
        ok_state="response_can_keep_up",
        daily_impact_cents=round(impact / onset),
        response_gap_days=response - onset,
        velocity_ratio=round(response / onset, 4),
    )


def contingency_adequacy(
    *,
    p50_cents: int,
    p80_cents: int,
    budget_cents: int,
) -> dict[str, Any]:
    """Contingency held against the p50-to-p80 spread.

    Budget between p50 and p80 holds part of the
    uncertainty allowance. Adequacy share states
    how much of the modelled spread is actually
    funded before overruns need new money.
    """
    p50 = require_cents(p50_cents, "p50_cents", allow_zero=False)
    p80 = require_cents(p80_cents, "p80_cents", allow_zero=False)
    budget = require_cents(budget_cents, "budget_cents", allow_zero=False)
    require_below(p50, "p50_cents", p80, "p80_cents", allow_equal=True)
    spread = p80 - p50
    contingency = budget - p50
    adequacy = contingency / spread if spread else None
    return verdict_result(
        (budget < p50, "budget_below_p50"),
        (adequacy is not None and adequacy < 0.5, "less_than_half_spread_funded"),
        (budget >= p80, "budget_covers_p80"),
        ok_state="contingency_partly_funded",
        contingency_cents=contingency,
        spread_cents=spread,
        adequacy_share=round(adequacy, 4) if adequacy is not None else None,
    )


def risk_appetite_breach(
    *,
    exposure_cents: int,
    appetite_cents: int,
    tolerance_cents: int,
) -> dict[str, Any]:
    """Exposure against appetite and tolerance limits.

    Appetite is the risk sought, tolerance the
    most that can be borne. Exposure between
    them is a governance conversation; beyond
    tolerance it is a breach.
    """
    exposure = require_cents(exposure_cents, "exposure_cents")
    appetite = require_cents(appetite_cents, "appetite_cents", allow_zero=False)
    tolerance = require_cents(tolerance_cents, "tolerance_cents", allow_zero=False)
    require_below(appetite, "appetite_cents", tolerance, "tolerance_cents", allow_equal=True)
    return verdict_result(
        (exposure > tolerance, "tolerance_breached"),
        (exposure > appetite, "above_appetite_within_tolerance"),
        ok_state="within_appetite",
        appetite_utilisation=round(exposure / appetite, 4),
        headroom_to_tolerance_cents=tolerance - exposure,
    )


def control_effectiveness(
    *,
    inherent_loss_cents: int,
    residual_loss_cents: int,
    control_cost_cents: int,
) -> dict[str, Any]:
    """Loss reduction bought per unit of control cost.

    Controls that cost more than the loss they
    remove are theatre. Reduction against cost
    states whether the control earns its keep
    or should be simplified.
    """
    inherent = require_cents(inherent_loss_cents, "inherent_loss_cents", allow_zero=False)
    residual = require_cents(residual_loss_cents, "residual_loss_cents")
    cost = require_cents(control_cost_cents, "control_cost_cents", allow_zero=False)
    require_below(
        residual, "residual_loss_cents", inherent, "inherent_loss_cents", allow_equal=True
    )
    reduction = inherent - residual
    return verdict_result(
        (reduction < cost, "control_costs_more_than_it_saves"),
        (reduction >= cost * 3, "control_highly_effective"),
        ok_state="control_pays_for_itself",
        reduction_cents=reduction,
        benefit_cost_ratio=round(reduction / cost, 4),
        residual_share=round(residual / inherent, 4),
    )


def tail_dependence(
    *,
    joint_exceedance_share: float,
    marginal_exceedance_share: float,
) -> dict[str, Any]:
    """Joint extremes against independence expectation.

    Risks that fail together in the tail break
    diversification exactly when it is needed.
    Joint against marginal squared states the
    tail dependence multiple.
    """
    joint = require_share(joint_exceedance_share, "joint_exceedance_share")
    marginal = require_positive(
        marginal_exceedance_share, "marginal_exceedance_share", max_value=1.0
    )
    require_below(joint, "joint_exceedance_share", marginal, "marginal", allow_equal=True)
    independent = marginal * marginal
    multiple = joint / independent if independent else None
    return verdict_result(
        (multiple is not None and multiple >= 5.0, "tail_dependence_severe"),
        (multiple is not None and multiple >= 2.0, "tail_dependence_material"),
        ok_state="tails_near_independent",
        independence_expectation=round(independent, 4),
        dependence_multiple=round(multiple, 4) if multiple is not None else None,
    )


def risk_transfer_price(
    *,
    expected_loss_cents: int,
    premium_cents: int,
    capital_relief_cents: int,
) -> dict[str, Any]:
    """Premium loading against expected loss and relief.

    Transfer priced far above expected loss
    buys capital relief, not risk reduction.
    Loading and relief per premium state
    which purchase is being made.
    """
    expected = require_cents(expected_loss_cents, "expected_loss_cents", allow_zero=False)
    premium = require_cents(premium_cents, "premium_cents", allow_zero=False)
    relief = require_cents(capital_relief_cents, "capital_relief_cents")
    loading = premium / expected
    return verdict_result(
        (loading >= 3.0, "premium_triple_expected_loss"),
        (relief < premium, "relief_below_premium_paid"),
        ok_state="transfer_price_workable",
        loading_multiple=round(loading, 4),
        relief_per_premium=round(relief / premium, 4),
    )


def concentration_limit(
    *,
    largest_exposure_cents: int,
    total_exposure_cents: int,
    limit_share: float,
) -> dict[str, Any]:
    """Largest single exposure against its limit.

    Concentration limits exist because single
    names fail singly. Largest share against
    limit states the headroom left.
    """
    largest = require_cents(largest_exposure_cents, "largest_exposure_cents")
    total = require_cents(total_exposure_cents, "total_exposure_cents", allow_zero=False)
    require_below(
        largest, "largest_exposure_cents", total, "total_exposure_cents", allow_equal=True
    )
    limit = require_share(limit_share, "limit_share")
    share = largest / total
    return verdict_result(
        (share > limit, "concentration_limit_breached"),
        (share > limit * 0.9, "concentration_near_limit"),
        ok_state="concentration_within_limit",
        largest_share=round(share, 4),
        headroom_cents=round(total * limit) - largest,
    )


def stress_loss_ratio(
    *,
    stressed_loss_cents: int,
    expected_loss_cents: int,
    capital_cents: int,
) -> dict[str, Any]:
    """Stressed loss against expectation and capital.

    Stress multiples that dwarf expectation
    reveal model fragility; stressed loss
    against capital states survivability.
    """
    stressed = require_cents(stressed_loss_cents, "stressed_loss_cents")
    expected = require_cents(expected_loss_cents, "expected_loss_cents", allow_zero=False)
    capital = require_cents(capital_cents, "capital_cents", allow_zero=False)
    return verdict_result(
        (stressed > capital, "stress_loss_exceeds_capital"),
        (stressed >= expected * 5, "stress_five_times_expected"),
        ok_state="stress_loss_absorbable",
        stress_multiple=round(stressed / expected, 4),
        capital_share=round(stressed / capital, 4),
    )


def model_risk_tier(
    *,
    model_impact_cents: int,
    model_complexity_score: float,
    validation_age_months: int,
) -> dict[str, Any]:
    """Model risk from impact, complexity, validation age.

    Unvalidated complex models moving large
    money are unpriced risk. Tier inputs state
    whether validation is overdue.
    """
    impact = require_cents(model_impact_cents, "model_impact_cents")
    complexity = require_finite_range(model_complexity_score, "model_complexity_score", 0.0, 10.0)
    age = require_count(validation_age_months, "validation_age_months", max_count=1200, min_count=0)
    score = complexity * (1.0 + age / 12.0)
    return verdict_result(
        (age >= 24 and complexity >= 7.0, "complex_model_validation_stale"),
        (score >= 10.0, "model_risk_score_high"),
        ok_state="model_risk_workable",
        risk_score=round(score, 4),
        impact_cents=impact,
    )


def third_party_dependency(
    *,
    critical_suppliers: int,
    single_source_suppliers: int,
    exit_plan_share: float,
) -> dict[str, Any]:
    """Single-source dependency among critical suppliers.

    Suppliers without alternatives or exit plans
    hold the programme hostage. Share and exit
    coverage state the exposure.
    """
    critical = require_population(critical_suppliers, "critical_suppliers")
    single = require_count(
        single_source_suppliers, "single_source_suppliers", max_count=1_000_000, min_count=0
    )
    require_below(
        single, "single_source_suppliers", critical, "critical_suppliers", allow_equal=True
    )
    exit_share = require_share(exit_plan_share, "exit_plan_share")
    share = single / critical
    return verdict_result(
        (share >= 0.5 and exit_share < 0.5, "single_source_without_exit_plans"),
        (share >= 0.5, "half_of_critical_suppliers_single_source"),
        ok_state="dependency_workable",
        single_source_share=round(share, 4),
        uncovered_suppliers=round(single * (1.0 - exit_share)),
    )


def contingency_release(
    *,
    contingency_cents: int,
    released_cents: int,
    risks_retired_share: float,
) -> dict[str, Any]:
    """Contingency released against risks retired.

    Releasing contingency faster than risks
    retire spends the buffer on hope. Release
    pace against retirement states discipline.
    """
    contingency = require_cents(contingency_cents, "contingency_cents", allow_zero=False)
    released = require_cents(released_cents, "released_cents")
    retired = require_share(risks_retired_share, "risks_retired_share")
    release_share = released / contingency
    return verdict_result(
        (release_share > retired * 1.5 and retired > 0, "contingency_released_ahead_of_risks"),
        (released > contingency, "released_more_than_held"),
        ok_state="release_in_line_with_retirement",
        release_share=round(release_share, 4),
        remaining_cents=contingency - released,
    )


def risk_register_ageing(
    *,
    risks_total: int,
    risks_stale: int,
    median_review_age_days: float,
) -> dict[str, Any]:
    """Stale risks and review age in the register.

    A register reviewed annually describes
    last year's dangers. Stale share and age
    state whether it is a living document.
    """
    total = require_population(risks_total, "risks_total")
    stale = require_count(risks_stale, "risks_stale", max_count=1_000_000, min_count=0)
    require_below(stale, "risks_stale", total, "risks_total", allow_equal=True)
    age = require_nonnegative(median_review_age_days, "median_review_age_days", max_value=36_500.0)
    return verdict_result(
        (age >= 365.0, "median_review_a_year_old"),
        (stale / total >= 0.25, "quarter_of_register_stale"),
        ok_state="register_current",
        stale_share=round(stale / total, 4),
    )


def single_point_of_failure(
    *,
    critical_components: int,
    redundant_components: int,
    failure_probability_share: float,
) -> dict[str, Any]:
    """Critical components without redundancy.

    One unredundant component caps system
    reliability at its own. Exposed count and
    probability state the cap.
    """
    critical = require_population(critical_components, "critical_components")
    redundant = require_count(
        redundant_components, "redundant_components", max_count=1_000_000, min_count=0
    )
    probability = require_share(failure_probability_share, "failure_probability_share")
    exposed = max(critical - redundant, 0)
    system_failure = 1.0 - (1.0 - probability) ** exposed if exposed else 0.0
    return verdict_result(
        (exposed >= 5, "many_single_points_of_failure"),
        (exposed >= 1, "single_point_of_failure_present"),
        ok_state="fully_redundant",
        exposed_components=exposed,
        system_failure_share=round(system_failure, 4),
    )


def cascade_failure_reach(
    *,
    initial_failures: int,
    total_components: int,
    coupling_share: float,
) -> dict[str, Any]:
    """Cascade reach from initial failures.

    Coupled components fail together. Expected
    cascade size states whether local damage
    stays local.
    """
    initial = require_population(initial_failures, "initial_failures")
    total = require_population(total_components, "total_components")
    require_below(initial, "initial_failures", total, "total_components", allow_equal=True)
    coupling = require_share(coupling_share, "coupling_share")
    expected = initial + coupling * (total - initial)
    return verdict_result(
        (expected / total >= 0.5, "cascade_reaches_half_system"),
        (coupling >= 0.5, "tightly_coupled_components"),
        ok_state="cascade_contained",
        expected_failures=round(expected, 4),
        cascade_share=round(expected / total, 4),
    )


def warning_time_adequacy(
    *,
    warning_hours: float,
    response_hours: float,
    evacuation_hours: float,
) -> dict[str, Any]:
    """Flood warning time against response need.

    Warning shorter than response plus
    evacuation is information without use.
    Margin states adequacy.
    """
    warning = require_nonnegative(warning_hours, "warning_hours", max_value=8760.0)
    response = require_nonnegative(response_hours, "response_hours", max_value=8760.0)
    evacuation = require_nonnegative(evacuation_hours, "evacuation_hours", max_value=8760.0)
    needed = response + evacuation
    return verdict_result(
        (warning < needed, "warning_shorter_than_response_need"),
        (warning < needed * 1.5, "warning_margin_thin"),
        ok_state="warning_adequate",
        margin_hours=round(warning - needed, 4),
        needed_hours=round(needed, 4),
    )


def detour_consequence(
    *,
    detour_km: float,
    vehicles_per_day: int,
    closure_days: int,
) -> dict[str, Any]:
    """Detour vehicle-kilometres from a closure.

    Closure consequence is detour length times
    traffic times days. Vehicle-kilometres
    state the network burden.
    """
    detour = require_nonnegative(detour_km, "detour_km", max_value=100_000.0)
    vehicles = require_count(vehicles_per_day, "vehicles_per_day", max_count=10_000_000)
    days = require_days(closure_days, "closure_days")
    burden = detour * vehicles * days
    return verdict_result(
        (burden >= 10_000_000, "detour_burden_severe"),
        (burden >= 1_000_000, "detour_burden_material"),
        ok_state="detour_burden_modest",
        vehicle_km=round(burden, 4),
        daily_vehicle_km=round(detour * vehicles, 4),
    )
