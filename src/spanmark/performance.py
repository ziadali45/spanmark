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
    return {
        "variance_cents": actual - estimated,
        "variance_pct": round(percent_change(actual, estimated), 2) if estimated else None,
        "on_time_pct": round(100.0 * int(row["on_time"] or 0) / dated, 2) if dated else None,
    }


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
    return store.fetch_all(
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
    result: dict[str, Any] = {"bridge_id": bridge_id, "bridge_code": bridge["code"]}
    if totals is not None:
        result.update({key: (value if value is not None else 0) for key, value in totals.items()})
    result["by_year"] = by_year
    return result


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
