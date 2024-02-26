"""Inspection programme: scheduling, completion, overdue detection.

Each inspection kind has a statutory-style interval; completing an
inspection derives the next due date from the completion date, never
from the scheduled date, so a late inspection does not compress the
following cycle.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    parse_date,
    require_actor,
    require_choice,
    require_int_range,
    require_text,
)

INSPECTION_KINDS = ("routine", "in_depth", "fracture_critical", "underwater", "damage")
INTERVAL_MONTHS = {
    "routine": 24,
    "in_depth": 72,
    "fracture_critical": 24,
    "underwater": 60,
    "damage": 6,
}
INSPECTION_STATUSES = ("scheduled", "in_progress", "completed", "cancelled")


def schedule_inspection(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    inspector: str,
    scheduled_on: str,
    due_on: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    kind = require_choice(kind, "kind", INSPECTION_KINDS)
    scheduled = parse_date(scheduled_on, "scheduled_on")
    due = parse_date(due_on, "due_on")
    if due < scheduled:
        raise ValidationError("due_on must not be before scheduled_on")
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": kind,
        "inspector": require_text(inspector, "inspector", max_length=120),
        "scheduled_on": scheduled.isoformat(),
        "due_on": due.isoformat(),
        "status": "scheduled",
        "notes": "",
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id, "bridge")
        if bridge["status"] == "retired":
            raise ValidationError("cannot schedule an inspection for a retired bridge")
        clash = store.fetch_one(
            "SELECT id FROM inspections WHERE bridge_id = ? AND kind = ? "
            "AND status IN ('scheduled', 'in_progress')",
            (bridge_id, kind),
        )
        if clash is not None:
            raise ValidationError(f"an open {kind} inspection already exists for this bridge")
        inspection_id = store.insert("inspections", values)
        store.audit(actor, "schedule", "inspection", inspection_id, kind)
        return store.require_row("inspections", inspection_id, "inspection")


def _transition(
    store: Store, actor: str, inspection_id: int, allowed: tuple[str, ...], target: str
) -> dict[str, Any]:
    inspection = store.require_row("inspections", inspection_id, "inspection")
    if inspection["status"] not in allowed:
        raise StateError(f"inspection is {inspection['status']}; cannot move to {target}")
    store.conn.execute("UPDATE inspections SET status = ? WHERE id = ?", (target, inspection_id))
    store.audit(actor, target, "inspection", inspection_id, "")
    return store.require_row("inspections", inspection_id, "inspection")


def start_inspection(store: Store, *, actor: str, inspection_id: int) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        return _transition(store, actor, inspection_id, ("scheduled",), "in_progress")


def cancel_inspection(store: Store, *, actor: str, inspection_id: int) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        return _transition(store, actor, inspection_id, ("scheduled", "in_progress"), "cancelled")


def complete_inspection(
    store: Store,
    *,
    actor: str,
    inspection_id: int,
    completed_on: str,
    condition: int,
    notes: str = "",
) -> dict[str, Any]:
    actor = require_actor(actor)
    completed = parse_date(completed_on, "completed_on")
    condition = require_int_range(condition, "condition", 0, 9)
    with store.transaction():
        inspection = store.require_row("inspections", inspection_id, "inspection")
        if inspection["status"] not in ("scheduled", "in_progress"):
            raise StateError(f"inspection is {inspection['status']}; cannot complete")
        if completed < date.fromisoformat(str(inspection["scheduled_on"])):
            raise ValidationError("completed_on must not be before scheduled_on")
        next_due = add_months(completed, INTERVAL_MONTHS[str(inspection["kind"])])
        store.conn.execute(
            "UPDATE inspections SET status = 'completed', completed_on = ?, "
            "condition = ?, next_due_on = ?, notes = ? WHERE id = ?",
            (completed.isoformat(), condition, next_due.isoformat(), notes.strip(), inspection_id),
        )
        store.audit(actor, "complete", "inspection", inspection_id, f"condition {condition}")
        return store.require_row("inspections", inspection_id, "inspection")


def list_inspections(
    store: Store, *, bridge_id: int | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", INSPECTION_STATUSES)
    return store.fetch_all(
        """
        SELECT i.*, b.code AS bridge_code FROM inspections i
        JOIN bridges b ON b.id = i.bridge_id
        WHERE (? IS NULL OR i.bridge_id = ?) AND (? IS NULL OR i.status = ?)
        ORDER BY i.due_on, i.id
        """,
        (bridge_id, bridge_id, status, status),
    )


def overdue_inspections(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Open inspections past due, with whole days overdue computed in SQL."""
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT i.*, b.code AS bridge_code,
               CAST(julianday(?) - julianday(i.due_on) AS INTEGER) AS days_overdue
        FROM inspections i JOIN bridges b ON b.id = i.bridge_id
        WHERE i.status IN ('scheduled', 'in_progress') AND i.due_on < ?
        ORDER BY days_overdue DESC, i.id
        """,
        (day, day),
    )
