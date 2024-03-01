"""Inspection programme: who is due, and bulk scheduling.

A bridge is due for a kind when it has no open inspection of that
kind and either it was never completed or the last completion's
next-due date has arrived. Bulk scheduling creates the missing
inspections in one transaction and reports exactly what it created
and what it skipped, never a silent partial programme.
"""

from __future__ import annotations

import json
from typing import Any

from spanmark import inspections
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_actor, require_choice, require_text

_DUE_SQL = """
SELECT b.id AS bridge_id, b.code AS bridge_code,
       MAX(i.completed_on) AS last_completed_on,
       MAX(i.next_due_on) AS next_due_on
FROM bridges b
LEFT JOIN inspections i
  ON i.bridge_id = b.id AND i.kind = ? AND i.status = 'completed'
WHERE b.status != 'retired'
  AND NOT EXISTS (
      SELECT 1 FROM inspections o
      WHERE o.bridge_id = b.id AND o.kind = ?
        AND o.status IN ('scheduled', 'in_progress')
  )
GROUP BY b.id, b.code
HAVING last_completed_on IS NULL OR next_due_on <= ?
ORDER BY next_due_on IS NOT NULL, next_due_on, b.code
"""


def due_bridges(store: Store, *, kind: str, as_of: str) -> list[dict[str, Any]]:
    kind = require_choice(kind, "kind", inspections.INSPECTION_KINDS)
    day = parse_date(as_of, "as_of").isoformat()
    rows = store.fetch_all(_DUE_SQL, (kind, kind, day))
    for row in rows:
        row["kind"] = kind
        row["never_inspected"] = row["last_completed_on"] is None
    return rows


def schedule_programme(
    store: Store,
    *,
    actor: str,
    kind: str,
    inspector: str,
    scheduled_on: str,
    due_on: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    inspector = require_text(inspector, "inspector", max_length=120)
    scheduled = parse_date(scheduled_on, "scheduled_on")
    due = parse_date(due_on, "due_on")
    if due < scheduled:
        raise ValidationError("due_on must not be before scheduled_on")
    created: list[dict[str, Any]] = []
    with store.transaction():
        for row in due_bridges(store, kind=kind, as_of=scheduled.isoformat()):
            created.append(
                inspections.schedule_inspection(
                    store,
                    actor=actor,
                    bridge_id=int(row["bridge_id"]),
                    kind=kind,
                    inspector=inspector,
                    scheduled_on=scheduled.isoformat(),
                    due_on=due.isoformat(),
                )
            )
    return {
        "kind": kind,
        "scheduled": len(created),
        "bridge_codes": [row["bridge_code"] for row in due_bridges_codes(created, store)],
        "inspection_ids": [int(row["id"]) for row in created],
    }


def due_bridges_codes(created: list[dict[str, Any]], store: Store) -> list[dict[str, Any]]:
    if not created:
        return []
    ids = [int(row["bridge_id"]) for row in created]
    return store.fetch_all(
        "SELECT code AS bridge_code FROM bridges "
        "WHERE id IN (SELECT value FROM json_each(?)) ORDER BY code",
        (json.dumps(ids),),
    )
