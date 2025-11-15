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
from datetime import date
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    parse_date,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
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
    return state_result(
        f"risk_band_{band}",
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
    limit = require_count(limit, "limit", max_count=100_000)
    ranked = risk_rows(store, as_of=as_of, bridge_ids=None)
    ranked.sort(key=lambda row: (-float(row["risk_score"]), str(row["bridge_code"])))
    return ranked[:limit]


def risk_bands(store: Store, *, as_of: str) -> dict[str, Any]:
    ranked = risk_rows(store, as_of=as_of, bridge_ids=None)
    bands = {band: sum(row["band"] == band for row in ranked) for band in ("high", "medium", "low")}
    return state_result(
        "high_band_bridges_present" if bands["high"] else "no_high_band_bridges",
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
    if total_area <= 0.0:
        raise ValidationError("at least one band must carry deck area")
    weighted = {band: areas[band] * BAND_EXPOSURE_WEIGHTS[band] for band in areas}
    total_weighted = sum(weighted.values())
    high_share = weighted["high"] / total_weighted if total_weighted else 0.0
    herfindahl = sum((area / total_area) ** 2 for area in areas.values())
    verdict = first_failure_state(
        (high_share >= 0.5, "exposure_concentrated_in_high_band"),
        (herfindahl >= 0.5, "single_band_dominates_area"),
        ok_state="exposure_spread_across_bands",
    )
    return state_result(
        verdict,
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
    verdict = first_failure_state(
        (crossing_year == 0, "already_high_band"),
        (
            crossing_year is not None and crossing_year != drift_only_year,
            "rating_step_forces_crossing",
        ),
        (crossing_year is not None, "drift_crosses_within_horizon"),
        ok_state="stays_below_high_band",
    )
    return state_result(
        verdict,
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
    stock = require_count(bridges_total, "bridges_total", max_count=100_000)
    tail_share = decile_sum / total_sum
    worst_share_of_tail = worst / decile_sum if decile_sum else 0.0
    decile_mean = decile_sum / decile_count if decile_count else 0.0
    stock_mean = total_sum / stock if stock else 0.0
    verdict = first_failure_state(
        (tail_share >= 0.5, "risk_concentrated_in_worst_decile"),
        (worst_share_of_tail >= 0.5, "single_bridge_dominates_the_tail"),
        (tail_share >= 0.3, "tail_carries_material_share"),
        ok_state="risk_spread_across_stock",
    )
    return state_result(
        verdict,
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
    verdict = first_failure_state(
        (
            bool(paperwork) and score - paperwork < band_floor,
            "band_held_by_paperwork_points",
        ),
        (stable_share >= 0.8, "score_mostly_structural"),
        (paperwork >= stable, "score_mostly_administrative"),
        ok_state="score_mixed_stable_and_paperwork",
    )
    return state_result(
        verdict,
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
    stale = require_finite_range(
        scores_before_last_inspection_share, "scores_before_last_inspection_share", 0.0, 1.0
    )
    high = require_finite_range(float(high_risk_bridges), "high_risk_bridges", 0.0, 1_000_000.0)
    planned = require_finite_range(high_risk_with_plan_share, "high_risk_with_plan_share", 0.0, 1.0)
    coverage = scored / total
    if high > 0 and planned < 0.5:
        verdict = "high_risk_bridges_without_plans"
    elif stale >= 0.4:
        verdict = "scores_predate_last_inspection"
    elif coverage < 0.8:
        verdict = "fifth_of_network_unscored"
    elif median > 365.0:
        verdict = "median_score_over_a_year_old"
    else:
        verdict = "risk_register_current"
    return state_result(
        verdict,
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
    funded = require_finite_range(
        funded_risk_reduction_share, "funded_risk_reduction_share", 0.0, 1.0
    )
    reported = require_finite_range(
        tolerance_breaches_reported_share, "tolerance_breaches_reported_share", 0.0, 1.0
    )
    above_share = above / total
    if above and reported < 0.5:
        verdict = "tolerance_breaches_unreported"
    elif above and years >= 3.0 and funded < 0.5:
        verdict = "tolerance_decoration_unfunded_breach"
    elif above_share >= 0.1:
        verdict = "tenth_of_network_above_tolerance"
    elif above == 0:
        verdict = "network_within_stated_appetite"
    else:
        verdict = "breaches_funded_and_reported"
    return state_result(
        verdict,
        above_tolerance_share=round(above_share, 4),
        median_years_above=years,
        funded_reduction_share=funded,
    )
