"""Work scheduling views: contractor load and calendar conflicts."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date


def contractor_calendar(
    store: Store, contractor_id: int, *, starts_on: str, ends_on: str
) -> list[dict[str, Any]]:
    store.require_row("contractors", contractor_id, "contractor")
    starts = parse_date(starts_on, "starts_on").isoformat()
    ends = parse_date(ends_on, "ends_on").isoformat()
    return store.fetch_all(
        """
        SELECT w.id, w.code, w.title, w.status, w.planned_start,
               w.planned_end, b.code AS bridge_code
        FROM work_orders w JOIN bridges b ON b.id = w.bridge_id
        WHERE w.contractor_id = ?
          AND w.status IN ('scheduled', 'in_progress')
          AND w.planned_start IS NOT NULL
          AND w.planned_start <= ?
          AND COALESCE(w.planned_end, w.planned_start) >= ?
        ORDER BY w.planned_start, w.id
        """,
        (contractor_id, ends, starts),
    )


def contractor_overlaps(store: Store) -> list[dict[str, Any]]:
    """Pairs of active orders for one contractor that overlap in time."""
    return store.fetch_all(
        """
        SELECT a.contractor_id, c.code AS contractor_code,
               a.code AS first_code, b.code AS second_code,
               a.planned_start AS first_start, a.planned_end AS first_end,
               b.planned_start AS second_start, b.planned_end AS second_end
        FROM work_orders a
        JOIN work_orders b
          ON b.contractor_id = a.contractor_id AND b.id > a.id
        JOIN contractors c ON c.id = a.contractor_id
        WHERE a.status IN ('scheduled', 'in_progress')
          AND b.status IN ('scheduled', 'in_progress')
          AND a.planned_start IS NOT NULL AND b.planned_start IS NOT NULL
          AND a.planned_start <= COALESCE(b.planned_end, b.planned_start)
          AND b.planned_start <= COALESCE(a.planned_end, a.planned_start)
        ORDER BY c.code, a.planned_start
        """
    )


def bridge_work_calendar(
    store: Store, bridge_id: int, *, starts_on: str, ends_on: str
) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    starts = parse_date(starts_on, "starts_on")
    ends = parse_date(ends_on, "ends_on")
    if ends < starts:
        raise ValidationError("ends_on must not be before starts_on")
    return store.fetch_all(
        """
        SELECT 'work' AS item, w.code AS ref, w.title AS label,
               w.planned_start AS starts_on,
               COALESCE(w.planned_end, w.planned_start) AS ends_on,
               w.status
        FROM work_orders w
        WHERE w.bridge_id = ? AND w.planned_start IS NOT NULL
          AND w.status NOT IN ('completed', 'cancelled')
          AND w.planned_start <= ? AND COALESCE(w.planned_end, w.planned_start) >= ?
        UNION ALL
        SELECT 'closure', CAST(c.id AS TEXT), c.reason,
               c.starts_on, c.ends_on, c.status
        FROM closures c
        WHERE c.bridge_id = ? AND c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        UNION ALL
        SELECT 'inspection', CAST(i.id AS TEXT), i.kind,
               i.scheduled_on, i.due_on, i.status
        FROM inspections i
        WHERE i.bridge_id = ? AND i.status IN ('scheduled', 'in_progress')
          AND i.scheduled_on <= ? AND i.due_on >= ?
        ORDER BY starts_on, item, ref
        """,
        (
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
        ),
    )
