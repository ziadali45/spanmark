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
from spanmark.validation import parse_date

SEVERITY_POINTS = {1: 100, 2: 60, 3: 30, 4: 10}
CRITICAL_KINDS = {"girder", "cable", "hanger", "bearing", "pier", "foundation"}
STATUS_POINTS = {"closed": 25, "restricted": 15, "open": 0, "retired": -50}


def defect_score(
    *, severity: int, discovered_on: str, element_kind: str, bridge_status: str, as_of: date
) -> dict[str, Any]:
    age_days = max(0, (as_of - date.fromisoformat(discovered_on)).days)
    severity_points = SEVERITY_POINTS[severity]
    age_points = min(40, age_days // 30)
    criticality_points = 20 if element_kind in CRITICAL_KINDS else 0
    status_points = STATUS_POINTS.get(bridge_status, 0)
    return {
        "score": severity_points + age_points + criticality_points + status_points,
        "severity_points": severity_points,
        "age_points": age_points,
        "age_days": age_days,
        "criticality_points": criticality_points,
        "status_points": status_points,
    }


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
