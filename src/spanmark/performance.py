"""Contractor and inspector performance from completed work.

Variance is actual minus estimate on completed orders; on-time means
completed on or before the planned end where one was set. Averages
are computed in SQL so they always match the underlying orders.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import percent_change, require_count, require_finite_range, state_result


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
    return state_result(
        "contractor_overrunning_estimates"
        if variance_pct is not None and variance_pct > 10.0
        else "contractor_within_estimates",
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
            state_result(
                "inspector_overloaded" if int(row["open_count"] or 0) >= 20 else "inspector_loaded"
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
    return state_result(
        "cost_history_recorded" if by_year else "no_completed_work_recorded",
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
    cancelled = require_finite_range(cancelled_share, "cancelled_share", 0.0, 1.0)
    variance_score = max(0.0, 100.0 - max(variance, 0.0) * 2.0)
    completion_score = 100.0 * (1.0 - cancelled)
    raw = 0.5 * on_time + 0.35 * variance_score + 0.15 * completion_score
    shrink = completed / (completed + 5.0) if completed else 0.0
    score = 50.0 + shrink * (raw - 50.0)
    if completed < 5:
        verdict = "insufficient_history_to_rank"
    elif score >= 75.0:
        verdict = "strong_contractor"
    elif score >= 60.0:
        verdict = "adequate_contractor"
    else:
        verdict = "contractor_needs_watching"
    return state_result(
        verdict,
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
    crews = require_count(crews_available, "crews_available", max_count=100_000)
    committed_days = require_finite_range(
        crew_days_committed, "crew_days_committed", 0.0, 10_000_000.0
    )
    period_days = require_finite_range(crew_days_in_period, "crew_days_in_period", 1.0, 366.0)
    reserve_share = require_finite_range(
        emergency_reserve_share, "emergency_reserve_share", 0.0, 1.0
    )
    programme_days = require_finite_range(
        programme_crew_days, "programme_crew_days", 0.0, 10_000_000.0
    )
    gross_capacity = crews * period_days
    reserve_days = gross_capacity * reserve_share
    usable_capacity = gross_capacity - reserve_days
    headroom_days = usable_capacity - committed_days
    shortfall_days = programme_days - headroom_days
    utilisation = committed_days / usable_capacity if usable_capacity else 0.0
    if shortfall_days > 0.0:
        verdict = "programme_exceeds_crew_capacity"
    elif utilisation >= 0.9:
        verdict = "capacity_committed_to_the_reserve"
    elif headroom_days >= programme_days * 2.0:
        verdict = "ample_capacity_headroom"
    else:
        verdict = "programme_fits_with_headroom"
    return state_result(
        verdict,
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
    largest = require_finite_range(largest_order_share, "largest_order_share", 0.0, 1.0)
    dated = require_finite_range(dated_share, "dated_share", 0.0, 1.0)
    standard_error = spread / completed**0.5 if completed else None
    if completed < 5:
        verdict = "too_few_orders_to_judge_variance"
    elif largest >= 0.5:
        verdict = "variance_is_one_large_order"
    elif dated < 0.5:
        verdict = "on_time_figure_covers_minority"
    elif standard_error is not None and abs(mean) > 2.0 * standard_error:
        verdict = "variance_bias_is_real_adjust_estimates"
    else:
        verdict = "variance_within_noise"
    return state_result(
        verdict,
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
    ranked = require_finite_range(float(contractors_ranked), "contractors_ranked", 1.0, 100_000.0)
    few = require_finite_range(
        float(contractors_with_few_orders), "contractors_with_few_orders", 0.0, 100_000.0
    )
    spread = require_finite_range(score_spread_points, "score_spread_points", 0.0, 1_000.0)
    churn = require_finite_range(
        rank_changes_last_year_share, "rank_changes_last_year_share", 0.0, 1.0
    )
    median = require_finite_range(
        orders_per_contractor_median, "orders_per_contractor_median", 0.0, 1_000_000.0
    )
    few_share = few / ranked
    if churn >= 0.7:
        verdict = "league_table_measures_luck"
    elif few_share >= 0.5:
        verdict = "half_the_table_rests_on_few_orders"
    elif spread < 5.0:
        verdict = "scores_do_not_separate_contractors"
    elif median >= 20.0:
        verdict = "league_table_ranks_signal"
    else:
        verdict = "league_table_thin_but_usable"
    return state_result(
        verdict,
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
    total = require_finite_range(float(measures_total), "measures_total", 1.0, 100_000.0)
    tied = require_finite_range(measures_tied_to_pay_share, "measures_tied_to_pay_share", 0.0, 1.0)
    improving = require_finite_range(measures_improving_share, "measures_improving_share", 0.0, 1.0)
    outcomes = require_finite_range(outcomes_improving_share, "outcomes_improving_share", 0.0, 1.0)
    changed = require_finite_range(
        float(measure_definitions_changed_last_year),
        "measure_definitions_changed_last_year",
        0.0,
        100_000.0,
    )
    gap = improving - outcomes
    if gap >= 0.4 and tied >= 0.5:
        verdict = "measures_improve_outcomes_do_not_gaming"
    elif changed >= total / 2.0:
        verdict = "ruler_moves_when_results_disappoint"
    elif tied >= 0.8:
        verdict = "every_measure_tied_to_pay"
    elif abs(gap) <= 0.1:
        verdict = "measures_track_outcomes"
    else:
        verdict = "gaming_risk_ordinary"
    return state_result(
        verdict,
        measure_outcome_gap_share=round(gap, 4),
        measures_tied_to_pay_share=tied,
        definitions_changed=int(changed),
    )
