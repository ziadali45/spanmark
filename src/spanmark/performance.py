"""Contractor and inspector performance from completed work.

Variance is actual minus estimate on completed orders; on-time means
completed on or before the planned end where one was set. Averages
are computed in SQL so they always match the underlying orders.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    percent_change,
    require_count,
    require_finite_range,
    require_fleet,
    require_population,
    require_positive,
    require_share,
    require_whole,
    verdict_result,
)


def _performance_fields(row: dict[str, Any]) -> dict[str, Any]:
    """Variance and on-time fields derived from one contractor row.

    Both divide by counts that can be zero for a contractor
    with no completed or dated work; the None answers are
    stated here so a new contractor never reads as 0% on
    time or exactly on estimate.
    """
    estimated = int(row["estimated_cents"])
    actual = int(row["actual_cents"])
    dated = int(row["dated_completions"] or 0)
    variance_pct = round(percent_change(actual, estimated), 2) if estimated else None
    return verdict_result(
        (variance_pct is not None and variance_pct > 10.0, "contractor_overrunning_estimates"),
        ok_state="contractor_within_estimates",
        variance_cents=actual - estimated,
        variance_pct=variance_pct,
        on_time_pct=round(100.0 * int(row["on_time"] or 0) / dated, 2) if dated else None,
    )


def contractor_performance(store: Store) -> list[dict[str, Any]]:
    rows = store.fetch_all(
        """
        SELECT c.id, c.code, c.name, c.active,
               COUNT(w.id) AS orders,
               SUM(w.status = 'completed') AS completed,
               SUM(w.status = 'cancelled') AS cancelled,
               COALESCE(SUM(CASE WHEN w.status = 'completed'
                                 THEN w.estimated_cents ELSE 0 END), 0)
                   AS estimated_cents,
               COALESCE(SUM(CASE WHEN w.status = 'completed'
                                 THEN w.actual_cents ELSE 0 END), 0)
                   AS actual_cents,
               SUM(w.status = 'completed' AND w.planned_end IS NOT NULL
                   AND w.completed_on <= w.planned_end) AS on_time,
               SUM(w.status = 'completed' AND w.planned_end IS NOT NULL)
                   AS dated_completions
        FROM contractors c
        LEFT JOIN work_orders w ON w.contractor_id = c.id
        GROUP BY c.id
        ORDER BY c.code
        """
    )
    for row in rows:
        row.update(_performance_fields(row))
    return rows


def inspector_workload(store: Store) -> list[dict[str, Any]]:
    rows = store.fetch_all(
        """
        SELECT inspector,
               COUNT(*) AS inspections,
               SUM(status = 'completed') AS completed,
               SUM(status IN ('scheduled', 'in_progress')) AS open_count,
               ROUND(AVG(CASE WHEN status = 'completed' THEN condition END), 2)
                   AS average_condition
        FROM inspections
        GROUP BY inspector
        ORDER BY open_count DESC, inspector
        """
    )
    for row in rows:
        row.update(
            verdict_result(
                (int(row["open_count"] or 0) >= 20, "inspector_overloaded"),
                ok_state="inspector_loaded",
            )
        )
    return rows


def bridge_cost_history(store: Store, bridge_id: int) -> dict[str, Any]:
    bridge = store.require_row("bridges", bridge_id)
    totals = store.fetch_one(
        """
        SELECT COUNT(*) AS orders,
               SUM(status = 'completed') AS completed,
               COALESCE(SUM(CASE WHEN status = 'completed'
                                 THEN actual_cents ELSE 0 END), 0) AS spent_cents,
               COALESCE(SUM(CASE WHEN status IN ('approved', 'scheduled',
                                                 'in_progress')
                                 THEN estimated_cents ELSE 0 END), 0)
                   AS committed_cents,
               MIN(completed_on) AS first_completed_on,
               MAX(completed_on) AS last_completed_on
        FROM work_orders WHERE bridge_id = ?
        """,
        (bridge_id,),
    )
    by_year = store.fetch_all(
        """
        SELECT CAST(strftime('%Y', completed_on) AS INTEGER) AS year,
               COUNT(*) AS completed,
               COALESCE(SUM(actual_cents), 0) AS spent_cents
        FROM work_orders
        WHERE bridge_id = ? AND status = 'completed'
        GROUP BY year ORDER BY year
        """,
        (bridge_id,),
    )
    totals = totals or {}
    return verdict_result(
        (bool(by_year), "cost_history_recorded"),
        ok_state="no_completed_work_recorded",
        bridge_id=bridge_id,
        bridge_code=bridge["code"],
        **{key: value or 0 for key, value in totals.items()},
        by_year=by_year,
    )


def contractor_scorecard(
    *,
    completed_orders: int,
    variance_pct: float,
    on_time_pct: float,
    cancelled_share: float,
) -> dict[str, Any]:
    """One contractor score that distrusts small samples.

    On-time share carries half the score, estimate variance
    and cancellations the rest, but a contractor with three
    perfect orders has not earned a perfect score: the raw
    score is shrunk toward the neutral fifty by the sample
    size, so history has to accumulate before the extremes
    are reachable.
    """
    completed = require_count(
        completed_orders, "completed_orders", max_count=1_000_000, min_count=0
    )
    variance = require_finite_range(variance_pct, "variance_pct", -90.0, 500.0)
    on_time = require_finite_range(on_time_pct, "on_time_pct", 0.0, 100.0)
    cancelled = require_share(cancelled_share, "cancelled_share")
    variance_score = max(0.0, 100.0 - max(variance, 0.0) * 2.0)
    completion_score = 100.0 * (1.0 - cancelled)
    raw = 0.5 * on_time + 0.35 * variance_score + 0.15 * completion_score
    shrink = completed / (completed + 5.0) if completed else 0.0
    score = 50.0 + shrink * (raw - 50.0)
    return verdict_result(
        (completed < 5, "insufficient_history_to_rank"),
        (score >= 75.0, "strong_contractor"),
        (score >= 60.0, "adequate_contractor"),
        ok_state="contractor_needs_watching",
        completed_orders=completed,
        raw_score=round(raw, 2),
        score=round(score, 2),
        shrink_share=round(shrink, 4),
    )


def capacity_headroom(
    *,
    crews_available: int,
    crew_days_committed: float,
    crew_days_in_period: float,
    emergency_reserve_share: float,
    programme_crew_days: float,
) -> dict[str, Any]:
    """Whether the contractor base can absorb the programme.

    Awarding work faster than crews exist to do it does not
    accelerate anything; it queues, and queued work ages
    into next year's backlog at this year's prices. The
    headroom calculation reserves a share of capacity for
    emergencies first, because a programme planned to one
    hundred percent of crew-days has already decided that
    the first storm or strike will be paid for by slipping
    planned work. What remains after commitments and the
    reserve is the honest capacity a new programme can
    claim, and expressing the shortfall in crews rather
    than days states the recruitment or procurement problem
    in the unit that solves it.
    """
    crews = require_fleet(crews_available, "crews_available")
    committed_days = require_finite_range(
        crew_days_committed, "crew_days_committed", 0.0, 10_000_000.0
    )
    period_days = require_finite_range(crew_days_in_period, "crew_days_in_period", 1.0, 366.0)
    reserve_share = require_share(emergency_reserve_share, "emergency_reserve_share")
    programme_days = require_finite_range(
        programme_crew_days, "programme_crew_days", 0.0, 10_000_000.0
    )
    gross_capacity = crews * period_days
    reserve_days = gross_capacity * reserve_share
    usable_capacity = gross_capacity - reserve_days
    headroom_days = usable_capacity - committed_days
    shortfall_days = programme_days - headroom_days
    utilisation = committed_days / usable_capacity if usable_capacity else 0.0
    return verdict_result(
        (shortfall_days > 0.0, "programme_exceeds_crew_capacity"),
        (utilisation >= 0.9, "capacity_committed_to_the_reserve"),
        (headroom_days >= programme_days * 2.0, "ample_capacity_headroom"),
        ok_state="programme_fits_with_headroom",
        gross_capacity_crew_days=round(gross_capacity, 1),
        reserve_crew_days=round(reserve_days, 1),
        headroom_crew_days=round(headroom_days, 1),
        shortfall_crew_days=round(max(shortfall_days, 0.0), 1),
        additional_crews_needed=round(max(shortfall_days, 0.0) / period_days, 2),
        committed_utilisation_share=round(utilisation, 4),
    )


def variance_credibility(
    *,
    completed_orders: int,
    mean_variance_pct: float,
    variance_spread_pct: float,
    largest_order_share: float,
    dated_share: float,
) -> dict[str, Any]:
    """Whether a contractor variance figure can be trusted.

    A mean variance over three orders, one of them
    enormous, is a story about that order wearing the
    contractor's name. Credibility weighs the count of
    completed orders, the spread around the mean, and
    the share of the money in the single largest job,
    because each decides whether the next estimate from
    this contractor should be adjusted by the mean or
    merely watched. The dated share matters separately:
    on-time percentages computed over the minority of
    orders that carried a planned end date describe the
    dated subset, and a contractor whose undated work
    is the late work will look punctual in exact
    proportion to how little was scheduled.
    """
    completed = require_count(
        completed_orders, "completed_orders", max_count=1_000_000, min_count=0
    )
    mean = require_finite_range(mean_variance_pct, "mean_variance_pct", -100.0, 1_000.0)
    spread = require_finite_range(variance_spread_pct, "variance_spread_pct", 0.0, 1_000.0)
    largest = require_share(largest_order_share, "largest_order_share")
    dated = require_share(dated_share, "dated_share")
    standard_error = spread / completed**0.5 if completed else None
    return verdict_result(
        (completed < 5, "too_few_orders_to_judge_variance"),
        (largest >= 0.5, "variance_is_one_large_order"),
        (dated < 0.5, "on_time_figure_covers_minority"),
        (
            standard_error is not None and abs(mean) > 2.0 * standard_error,
            "variance_bias_is_real_adjust_estimates",
        ),
        ok_state="variance_within_noise",
        completed_orders=completed,
        mean_variance_pct=mean,
        standard_error_pct=round(standard_error, 3) if standard_error is not None else None,
        largest_order_share=largest,
    )


def league_table_honesty(
    *,
    contractors_ranked: int,
    contractors_with_few_orders: int,
    score_spread_points: float,
    rank_changes_last_year_share: float,
    orders_per_contractor_median: float,
) -> dict[str, Any]:
    """Whether a contractor league table ranks signal or noise.

    Ranking contractors on a handful of orders each
    produces a table that reshuffles yearly while
    looking precise, and procurement decisions follow
    the shuffle. Few-order share states how much of the
    table rests on thin evidence; score spread states
    whether the ranking separates anyone; rank churn
    is the empirical verdict — a table whose order
    mostly changes each year was measuring luck.
    """
    ranked = require_whole(
        contractors_ranked, "contractors_ranked", max_value=100_000.0, min_value=1.0
    )
    few = require_finite_range(
        float(contractors_with_few_orders), "contractors_with_few_orders", 0.0, 100_000.0
    )
    spread = require_finite_range(score_spread_points, "score_spread_points", 0.0, 1_000.0)
    churn = require_share(rank_changes_last_year_share, "rank_changes_last_year_share")
    median = require_finite_range(
        orders_per_contractor_median, "orders_per_contractor_median", 0.0, 1_000_000.0
    )
    few_share = few / ranked
    return verdict_result(
        (churn >= 0.7, "league_table_measures_luck"),
        (few_share >= 0.5, "half_the_table_rests_on_few_orders"),
        (spread < 5.0, "scores_do_not_separate_contractors"),
        (median >= 20.0, "league_table_ranks_signal"),
        ok_state="league_table_thin_but_usable",
        few_order_share=round(few_share, 4),
        score_spread_points=spread,
        rank_churn_share=churn,
    )


def target_gaming_risk(
    *,
    measures_total: int,
    measures_tied_to_pay_share: float,
    measures_improving_share: float,
    outcomes_improving_share: float,
    measure_definitions_changed_last_year: int,
) -> dict[str, Any]:
    """Whether performance measures invite gaming.

    Measures tied to pay improve whether or not
    outcomes do. The gap between measure improvement
    and outcome improvement states the gaming;
    definition changes state whether the ruler
    itself moves when results disappoint.
    """
    total = require_whole(measures_total, "measures_total", max_value=100_000.0, min_value=1.0)
    tied = require_share(measures_tied_to_pay_share, "measures_tied_to_pay_share")
    improving = require_share(measures_improving_share, "measures_improving_share")
    outcomes = require_share(outcomes_improving_share, "outcomes_improving_share")
    changed = require_finite_range(
        float(measure_definitions_changed_last_year),
        "measure_definitions_changed_last_year",
        0.0,
        100_000.0,
    )
    gap = improving - outcomes
    return verdict_result(
        (gap >= 0.4 and tied >= 0.5, "measures_improve_outcomes_do_not_gaming"),
        (changed >= total / 2.0, "ruler_moves_when_results_disappoint"),
        (tied >= 0.8, "every_measure_tied_to_pay"),
        (abs(gap) <= 0.1, "measures_track_outcomes"),
        ok_state="gaming_risk_ordinary",
        measure_outcome_gap_share=round(gap, 4),
        measures_tied_to_pay_share=tied,
        definitions_changed=int(changed),
    )


def estimate_accuracy_band(
    *,
    estimates_within_band: int,
    estimates_total: int,
    band_share: float,
) -> dict[str, Any]:
    """Estimates landing inside the accuracy band.

    Estimators judged on band hit-rate improve
    calibration. Hit share states accuracy.
    """
    within = require_population(estimates_within_band, "estimates_within_band")
    total = require_population(estimates_total, "estimates_total")
    band = require_share(band_share, "band_share")
    hit = within / total
    return verdict_result(
        (hit < 0.5, "estimates_usually_outside_band"),
        (hit < 0.8, "estimate_accuracy_weak"),
        ok_state="estimates_calibrated",
        hit_share=round(hit, 4),
        band_share=band,
    )


def repeat_defect_rate(
    *,
    repeat_defects: int,
    total_defects: int,
    repairs_completed: int,
) -> dict[str, Any]:
    """Defects recurring after repair.

    Repeat defects indict repair quality.
    Recurrence share states whether fixes
    hold.
    """
    repeats = require_count(repeat_defects, "repeat_defects", max_count=1_000_000, min_count=0)
    total = require_population(total_defects, "total_defects")
    repairs = require_population(repairs_completed, "repairs_completed")
    share = repeats / total
    return verdict_result(
        (share >= 0.2, "fifth_of_defects_recur"),
        (share >= 0.1, "defect_recurrence_material"),
        ok_state="repairs_hold",
        repeat_share=round(share, 4),
        repeats_per_repair=round(repeats / repairs, 4),
    )


def inspector_throughput(
    *,
    inspections_completed: int,
    inspector_days: float,
    bridges_per_inspection: float,
) -> dict[str, Any]:
    """Inspections per inspector-day.

    Throughput far above peers suggests
    shallow inspections. Rate states it.
    """
    completed = require_population(inspections_completed, "inspections_completed")
    days = require_positive(inspector_days, "inspector_days", max_value=1e9)
    per_inspection = require_positive(
        bridges_per_inspection, "bridges_per_inspection", max_value=1000.0
    )
    rate = completed / days
    return verdict_result(
        (rate >= 4.0, "inspection_throughput_suspiciously_high"),
        (rate < 0.5, "inspection_throughput_low"),
        ok_state="inspection_throughput_ordinary",
        inspections_per_day=round(rate, 4),
        bridges_per_day=round(rate * per_inspection, 4),
    )


def defect_closure_rate(
    *,
    defects_closed: int,
    defects_opened: int,
    period_days: int,
) -> dict[str, Any]:
    """Defect closures against new defects.

    Closing slower than discovery grows the
    backlog. Ratio states direction.
    """
    closed = require_count(defects_closed, "defects_closed", max_count=1_000_000, min_count=0)
    opened = require_population(defects_opened, "defects_opened")
    days = require_count(period_days, "period_days", max_count=36_500)
    ratio = closed / opened
    return verdict_result(
        (ratio < 0.8, "defect_backlog_growing"),
        (ratio < 1.0, "defect_closures_lagging"),
        ok_state="defect_backlog_shrinking",
        closure_ratio=round(ratio, 4),
        net_change=opened - closed,
        period_days=days,
    )
