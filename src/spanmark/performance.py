"""Contractor and inspector performance from completed work.

Variance is actual minus estimate on completed orders; on-time means
completed on or before the planned end where one was set. Averages
are computed in SQL so they always match the underlying orders.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import percent_change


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
