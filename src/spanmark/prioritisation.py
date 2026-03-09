"""Backlog prioritisation: which defects and work come first.

The score blends severity, age, element criticality, and bridge
status with explicit weights. It ranks; it never decides. A severity
1 defect on a closed bridge still outranks cosmetic work, because
closure is often the symptom the defect caused.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_cents,
    require_count,
    require_finite_range,
    require_fleet,
    require_population,
    require_share,
    verdict_result,
)

SEVERITY_POINTS = {1: 100, 2: 60, 3: 30, 4: 10}
CRITICAL_KINDS = {"girder", "cable", "hanger", "bearing", "pier", "foundation"}
STATUS_POINTS = {"closed": 25, "restricted": 15, "open": 0, "retired": -50}
# Age points accrue a point a month to this cap; beyond it a
# defect is as old as the ranking can express, and only
# severity or status can move it further.
AGE_POINTS_CAP = 40


def _budget(budget_cents: int) -> int:
    """A positive prioritisation budget in cents, bounded once for both screens."""
    return require_cents(budget_cents, "budget_cents", allow_zero=False)


DAYS_PER_AGE_POINT = 30


def defect_score(
    *, severity: int, discovered_on: str, element_kind: str, bridge_status: str, as_of: date
) -> dict[str, Any]:
    age_days = max(0, (as_of - parse_date(discovered_on, "discovered_on")).days)
    severity_points = SEVERITY_POINTS[severity]
    age_points = min(AGE_POINTS_CAP, age_days // DAYS_PER_AGE_POINT)
    criticality_points = 20 if element_kind in CRITICAL_KINDS else 0
    status_points = STATUS_POINTS.get(bridge_status, 0)
    score = severity_points + age_points + criticality_points + status_points
    return verdict_result(
        (score >= 100, "defect_urgent"),
        ok_state="defect_ranked",
        score=score,
        severity_points=severity_points,
        age_points=age_points,
        age_days=age_days,
        criticality_points=criticality_points,
        status_points=status_points,
    )


def ranked_defects(store: Store, *, as_of: str, limit: int = 50) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of")
    rows = store.fetch_all(
        """
        SELECT d.id, d.category, d.severity, d.status, d.discovered_on,
               d.estimated_cost_cents, e.kind AS element_kind,
               b.code AS bridge_code, b.status AS bridge_status
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE d.status IN ('open', 'monitor', 'repair_planned')
        """
    )
    for row in rows:
        row.update(
            defect_score(
                severity=int(row["severity"]),
                discovered_on=str(row["discovered_on"]),
                element_kind=str(row["element_kind"]),
                bridge_status=str(row["bridge_status"]),
                as_of=day,
            )
        )
    rows.sort(key=lambda row: (-int(row["score"]), int(row["id"])))
    return rows[:limit]


def _frontier_step(
    frontier: list[tuple[int, int, tuple[int, ...]]],
    *,
    defect_id: int,
    cost: int,
    score: int,
    budget: int,
) -> list[tuple[int, int, tuple[int, ...]]]:
    """Fold one defect into the Pareto frontier of spend against score.

    Entries are (spend, score, defect ids). Growing every
    entry by this defect and then pruning dominated entries
    keeps the frontier exact: an entry survives only if no
    cheaper entry scores as much.
    """
    grown = [
        (spend + cost, total + score, (*ids, defect_id))
        for spend, total, ids in frontier
        if spend + cost <= budget
    ]
    pruned: list[tuple[int, int, tuple[int, ...]]] = []
    best_score = -1
    for spend, total, ids in sorted(frontier + grown):
        if total > best_score:
            pruned.append((spend, total, ids))
            best_score = total
    return pruned


def budget_selection(store: Store, *, as_of: str, budget_cents: int) -> dict[str, Any]:
    """Highest-scoring set of open defects a budget can clear.

    Ranking alone spends greedily: one expensive severity-1
    defect can crowd out five cheaper ones whose combined
    score is higher. The Pareto frontier keeps, for every
    reachable spend, only the best score at or below it, so
    the answer is the exact optimum for the scored backlog
    rather than the order the list happened to be in.
    Defects without an estimate cannot be priced into the
    set and are reported separately instead of guessed at.
    """
    budget = _budget(budget_cents)
    ranked = ranked_defects(store, as_of=as_of, limit=10_000)
    priced = [row for row in ranked if int(row["estimated_cost_cents"] or 0) > 0]
    frontier: list[tuple[int, int, tuple[int, ...]]] = [(0, 0, ())]
    for row in priced:
        frontier = _frontier_step(
            frontier,
            defect_id=int(row["id"]),
            cost=int(row["estimated_cost_cents"]),
            score=int(row["score"]),
            budget=budget,
        )
    spend, total, chosen = frontier[-1]
    chosen_ids = set(chosen)
    severe_left = sum(
        1 for row in priced if int(row["severity"]) == 1 and int(row["id"]) not in chosen_ids
    )
    return verdict_result(
        (bool(severe_left), "severe_defects_left_unfunded"),
        ok_state="budget_clears_severe_defects",
        budget_cents=budget,
        spend_cents=spend,
        unspent_cents=budget - spend,
        total_score=total,
        selected_defect_ids=sorted(chosen_ids),
        selected=[row for row in priced if int(row["id"]) in chosen_ids],
        unpriced_defects=len(ranked) - len(priced),
        severe_left_unfunded=severe_left,
    )


def bundle_saving(
    *,
    defect_count: int,
    mobilisation_cents: int,
    repair_cents_each: int,
    coordination_share: float,
) -> dict[str, Any]:
    """Saving from clearing one bridge's defects in a single visit.

    Mobilisation — access, traffic management, crew travel —
    is paid per visit, not per defect, so ranked lists that
    scatter a bridge's defects across years pay it repeatedly.
    Bundling pays it once plus a coordination overhead on the
    repair sum; the saving share says whether holding minor
    defects for the bundle beats fixing each on discovery.
    """
    count = require_count(defect_count, "defect_count", max_count=10_000)
    mobilisation = require_cents(mobilisation_cents, "mobilisation_cents")
    repair = require_cents(repair_cents_each, "repair_cents_each", allow_zero=False)
    coordination = require_share(coordination_share, "coordination_share")
    separate = count * (mobilisation + repair)
    bundled = mobilisation + round(count * repair * (1.0 + coordination))
    saving = separate - bundled
    saving_share = saving / separate if separate else 0.0
    return verdict_result(
        (count == 1, "single_defect_nothing_to_bundle"),
        (saving_share >= 0.2, "bundle_the_visit"),
        (saving > 0, "bundling_saves_a_little"),
        ok_state="coordination_eats_the_saving",
        defect_count=count,
        separate_visits_cents=separate,
        bundled_visit_cents=bundled,
        saving_cents=saving,
        saving_share=round(saving_share, 4),
    )


def score_ageing_outlook(
    *,
    severity: int,
    age_days: int,
    critical_element: int,
    status_points: int,
    horizon_days: int,
) -> dict[str, Any]:
    """How a defect's priority score ages if nobody touches it.

    Severity and criticality are fixed at discovery, but age
    points accrue monthly to a cap, so a minor defect left
    alone eventually outranks a fresh moderate one. Stating
    the score now, at the horizon, and the days until age
    stops adding points names when waiting stops changing
    the ranking and only the defect itself matters.
    """
    severity_level = require_count(severity, "severity", max_count=4)
    age = require_count(age_days, "age_days", max_count=36_500, min_count=0)
    critical = require_count(critical_element, "critical_element", max_count=1, min_count=0)
    status = require_count(status_points, "status_points", max_count=25, min_count=0)
    horizon = require_count(horizon_days, "horizon_days", max_count=36_500, min_count=0)
    fixed_points = SEVERITY_POINTS[severity_level] + 20 * critical + status
    age_points_now = min(AGE_POINTS_CAP, age // DAYS_PER_AGE_POINT)
    age_points_later = min(AGE_POINTS_CAP, (age + horizon) // DAYS_PER_AGE_POINT)
    days_to_cap = max(AGE_POINTS_CAP * DAYS_PER_AGE_POINT - age, 0)
    return verdict_result(
        (age_points_now >= AGE_POINTS_CAP, "age_points_already_capped"),
        (days_to_cap <= horizon, "age_points_cap_within_horizon"),
        ok_state="score_still_ageing_at_horizon",
        score_now=fixed_points + age_points_now,
        score_at_horizon=fixed_points + age_points_later,
        age_points_now=age_points_now,
        days_until_age_cap=days_to_cap,
    )


def backlog_value(store: Store) -> list[dict[str, Any]]:
    """Open defect count and estimated cost by severity, in SQL."""
    return store.fetch_all(
        """
        SELECT severity, COUNT(*) AS defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS estimated_cents
        FROM defects
        WHERE status IN ('open', 'monitor', 'repair_planned')
        GROUP BY severity
        ORDER BY severity
        """
    )


def ranked_work(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Approved/scheduled work ranked by priority, then start date."""
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT w.id, w.code, w.title, w.priority, w.status,
               w.estimated_cents, w.planned_start, b.code AS bridge_code,
               CASE WHEN w.planned_start IS NOT NULL AND w.planned_start < ?
                    THEN CAST(julianday(?) - julianday(w.planned_start) AS INTEGER)
                    ELSE 0 END AS days_late
        FROM work_orders w JOIN bridges b ON b.id = w.bridge_id
        WHERE w.status IN ('approved', 'scheduled', 'in_progress')
        ORDER BY CASE w.priority
                   WHEN 'emergency' THEN 0 WHEN 'high' THEN 1
                   WHEN 'normal' THEN 2 ELSE 3 END,
                 days_late DESC, w.planned_start, w.id
        """,
        (day, day),
    )


def score_composition(
    *,
    severity_points: int,
    age_points: int,
    criticality_points: int,
    status_points: int,
    cutoff_score: int,
) -> dict[str, Any]:
    """What a defect's ranking is actually made of.

    Two defects can share a score for opposite reasons: one
    severe and new, one minor and ancient on a closed
    bridge. The ranking treats them as equals, but the
    response should not — the first wants an engineer, the
    second wants a decision about the closure. Decomposing
    the score into shares names the dominant driver, and
    measuring the distance to the funding cutoff states how
    much of that driver would have to change before the
    defect moves lists. A score dominated by age is a
    statement about the owner's backlog discipline; a score
    dominated by severity is a statement about the bridge.
    Reporting both in one verdict keeps the ranking honest
    about which conversation it is asking for.
    """
    parts = {
        "severity": require_count(severity_points, "severity_points", max_count=1_000, min_count=0),
        "age": require_count(age_points, "age_points", max_count=1_000, min_count=0),
        "criticality": require_count(
            criticality_points, "criticality_points", max_count=1_000, min_count=0
        ),
        "status": require_count(status_points, "status_points", max_count=1_000, min_count=-100),
    }
    cutoff = require_count(cutoff_score, "cutoff_score", max_count=10_000, min_count=0)
    total_score = sum(parts.values())
    dominant_driver = max(parts, key=lambda name: parts[name])
    dominant_share = parts[dominant_driver] / total_score if total_score else 0.0
    margin_to_cutoff = total_score - cutoff
    return verdict_result(
        (total_score <= 0, "score_has_no_positive_driver"),
        (dominant_share >= 0.6, f"score_dominated_by_{dominant_driver}"),
        (margin_to_cutoff >= 0, "above_cutoff_mixed_drivers"),
        ok_state="below_cutoff_mixed_drivers",
        total_score=total_score,
        dominant_driver=dominant_driver,
        dominant_share=round(dominant_share, 4),
        margin_to_cutoff=margin_to_cutoff,
        shares={
            name: round(points / total_score, 4) if total_score else 0.0
            for name, points in parts.items()
        },
    )


def cutoff_sensitivity(
    *,
    defects_above_cutoff: int,
    defects_within_ten_points: int,
    budget_cents: int,
    cost_above_cutoff_cents: int,
    cost_within_band_cents: int,
) -> dict[str, Any]:
    """How much the funded set depends on where the line sits.

    A cutoff converts a ranking into a programme, and
    the defects just below it are usually
    indistinguishable from the ones just above. Where
    the band within ten points holds as many defects
    as the funded set, the cutoff is doing real
    rationing and small scoring changes — an inspector
    a grade harsher, a month of ageing — move work in
    and out of the year. Where the band is nearly
    empty, the ranking has a natural break and the
    cutoff is merely naming it. The cost of the band
    against the budget states what buying the argument
    away would take: sometimes the honest answer to a
    cutoff dispute is that including the whole band
    costs less than the meeting about it.
    """
    above = require_count(
        defects_above_cutoff, "defects_above_cutoff", max_count=1_000_000, min_count=0
    )
    band = require_count(
        defects_within_ten_points, "defects_within_ten_points", max_count=1_000_000, min_count=0
    )
    budget = _budget(budget_cents)
    above_cost = require_cents(cost_above_cutoff_cents, "cost_above_cutoff_cents")
    band_cost = require_cents(cost_within_band_cents, "cost_within_band_cents")
    band_ratio = band / above if above else 0.0
    return verdict_result(
        (above == 0, "nothing_above_cutoff"),
        (
            band_cost <= budget - above_cost and band > 0,
            "whole_band_affordable_include_it",
        ),
        (band_ratio >= 1.0, "cutoff_rations_among_equals"),
        (band_ratio >= 0.5, "cutoff_band_material"),
        ok_state="ranking_has_natural_break",
        defects_above_cutoff=above,
        defects_in_band=band,
        band_to_funded_ratio=round(band_ratio, 4),
        band_cost_share_of_budget=round(band_cost / budget, 4),
    )


def ranking_stability(
    *,
    items_ranked: int,
    items_moved_top_decile: int,
    weight_change_share: float,
) -> dict[str, Any]:
    """Rank movement under a weight change.

    Rankings that flip with small weight
    changes are opinion, not analysis.
    Movement share states stability.
    """
    ranked = require_population(items_ranked, "items_ranked")
    moved = require_count(
        items_moved_top_decile, "items_moved_top_decile", max_count=1_000_000, min_count=0
    )
    change = require_share(weight_change_share, "weight_change_share")
    top_decile = max(ranked // 10, 1)
    movement = moved / top_decile
    return verdict_result(
        (movement >= 0.5, "ranking_unstable_under_weights"),
        (movement >= 0.25, "ranking_sensitive_to_weights"),
        ok_state="ranking_stable",
        top_decile_size=top_decile,
        movement_share=round(movement, 4),
        weight_change_share=change,
    )


def priority_inflation(
    *,
    urgent_items: int,
    total_items: int,
    urgent_capacity_per_year: int,
) -> dict[str, Any]:
    """Urgent labels against urgent capacity.

    When everything is urgent, nothing is.
    Urgent share against yearly capacity
    states the inflation.
    """
    urgent = require_population(urgent_items, "urgent_items")
    total = require_population(total_items, "total_items")
    capacity = require_count(
        urgent_capacity_per_year, "urgent_capacity_per_year", max_count=1_000_000
    )
    share = urgent / total
    return verdict_result(
        (urgent > capacity * 3, "urgent_queue_years_long"),
        (share >= 0.3, "urgent_labels_inflated"),
        ok_state="urgent_labels_credible",
        urgent_share=round(share, 4),
        urgent_years=round(urgent / capacity, 4),
    )


def benefit_cost_ranking(
    *,
    benefit_cents: int,
    cost_cents: int,
    risk_reduction_share: float,
) -> dict[str, Any]:
    """Benefit-cost ratio with risk reduction.

    Ranking by ratio alone favours tiny cheap
    wins. Ratio and risk share state both.
    """
    benefit = require_cents(benefit_cents, "benefit_cents")
    cost = require_cents(cost_cents, "cost_cents", allow_zero=False)
    risk = require_share(risk_reduction_share, "risk_reduction_share")
    ratio = benefit / cost
    return verdict_result(
        (ratio < 1.0, "benefit_below_cost"),
        (ratio >= 3.0 and risk < 0.05, "ratio_high_risk_reduction_low"),
        ok_state="benefit_justifies_cost",
        benefit_cost_ratio=round(ratio, 4),
        net_benefit_cents=benefit - cost,
    )


def queue_ageing_profile(
    *,
    items_over_year: int,
    items_total: int,
    median_age_days: float,
) -> dict[str, Any]:
    """Backlog items ageing past a year.

    Old queue items are decisions deferred.
    Share and median age state neglect.
    """
    old = require_population(items_over_year, "items_over_year")
    total = require_population(items_total, "items_total")
    median_age = require_finite_range(median_age_days, "median_age_days", 0.0, 36_500.0)
    share = old / total
    return verdict_result(
        (share >= 0.4, "backlog_mostly_stale"),
        (median_age >= 365.0, "median_backlog_item_a_year_old"),
        ok_state="queue_turning_over",
        stale_share=round(share, 4),
    )


def severity_age_matrix(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Open defects cross-tabulated by severity and age band.

    Severity alone hides neglect: a severity-two defect
    open for three years is a different decision from one
    found last month. The matrix keeps both axes visible
    so ageing severe work cannot hide inside totals.
    """
    day = parse_date(as_of, "as_of").isoformat()
    rows = store.fetch_all(
        """
        SELECT d.severity AS severity,
               CASE
                   WHEN julianday(?) - julianday(d.discovered_on) >= 730
                       THEN 'over_two_years'
                   WHEN julianday(?) - julianday(d.discovered_on) >= 365
                       THEN 'one_to_two_years'
                   WHEN julianday(?) - julianday(d.discovered_on) >= 90
                       THEN 'three_to_twelve_months'
                   ELSE 'under_three_months'
               END AS age_band,
               COUNT(*) AS defects,
               COALESCE(SUM(d.estimated_cost_cents), 0) AS estimated_cents,
               MIN(d.discovered_on) AS oldest_discovered_on
        FROM defects d
        WHERE d.status IN ('open', 'monitor', 'repair_planned')
        GROUP BY d.severity, age_band
        ORDER BY d.severity ASC,
                 CASE age_band
                     WHEN 'over_two_years' THEN 0
                     WHEN 'one_to_two_years' THEN 1
                     WHEN 'three_to_twelve_months' THEN 2
                     ELSE 3
                 END
        """,
        (day, day, day),
    )
    for row in rows:
        stale_severe = row["severity"] <= 2 and row["age_band"] == "over_two_years"
        row["state"] = "severe_defects_stale" if stale_severe else "matrix_cell_current"
    return rows


def bridge_defect_burden(store: Store, *, limit: int = 20) -> list[dict[str, Any]]:
    """Bridges carrying the heaviest open-defect burden.

    Burden weights severity and estimated cost together,
    because ten cosmetic defects and one structural
    defect are not the same programme problem. Ranking
    by weighted burden surfaces bridges where a single
    intervention package clears the most risk.
    """
    bounded = require_fleet(limit, "limit")
    rows = store.fetch_all(
        """
        SELECT b.id AS bridge_id,
               b.code AS bridge_code,
               b.name AS bridge_name,
               b.status AS bridge_status,
               COUNT(d.id) AS open_defects,
               SUM(d.severity = 1) AS severity_one,
               SUM(d.severity = 2) AS severity_two,
               COALESCE(SUM(d.estimated_cost_cents), 0) AS estimated_cents,
               COALESCE(SUM((5 - d.severity) * 25), 0) AS burden_points
        FROM bridges b
        JOIN spans s ON s.bridge_id = b.id
        JOIN elements e ON e.span_id = s.id
        JOIN defects d ON d.element_id = e.id
        WHERE d.status IN ('open', 'monitor', 'repair_planned')
          AND b.status != 'retired'
        GROUP BY b.id, b.code, b.name, b.status
        ORDER BY burden_points DESC, estimated_cents DESC, b.code ASC
        LIMIT ?
        """,
        (bounded,),
    )
    for row in rows:
        row["state"] = "bridge_burden_severe" if row["severity_one"] else "bridge_burden_managed"
    return rows
