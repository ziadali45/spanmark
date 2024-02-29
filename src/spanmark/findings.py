"""Element findings recorded during an inspection.

A finding ties one element to one inspection with a condition score.
The element must belong to the inspected bridge, and one inspection
records at most one finding per element: a second score for the same
element in the same visit is a correction, not new data, and must be
made by amending rather than duplicating.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from spanmark.validation import require_actor, require_int_range, require_text


def record_finding(
    store: Store,
    *,
    actor: str,
    inspection_id: int,
    element_id: int,
    condition: int,
    note: str = "",
) -> dict[str, Any]:
    actor = require_actor(actor)
    condition = require_int_range(condition, "condition", 0, 9)
    with store.transaction():
        inspection = store.require_row("inspections", inspection_id, "inspection")
        if inspection["status"] not in ("in_progress", "completed"):
            raise StateError(f"inspection is {inspection['status']}; findings need an open visit")
        owner = store.fetch_one(
            "SELECT s.bridge_id AS bridge_id FROM elements e "
            "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
            (element_id,),
        )
        if owner is None:
            store.require_row("elements", element_id, "element")
        elif int(owner["bridge_id"]) != int(inspection["bridge_id"]):
            raise ValidationError("element belongs to a different bridge")
        clash = store.fetch_one(
            "SELECT id FROM findings WHERE inspection_id = ? AND element_id = ?",
            (inspection_id, element_id),
        )
        if clash is not None:
            raise ConflictError("this inspection already has a finding for the element")
        finding_id = store.insert(
            "findings",
            {
                "inspection_id": inspection_id,
                "element_id": element_id,
                "condition": condition,
                "note": note.strip()[:500],
            },
        )
        store.audit(actor, "record", "finding", finding_id, f"condition {condition}")
        return store.require_row("findings", finding_id, "finding")


def amend_finding(
    store: Store, *, actor: str, finding_id: int, condition: int, note: str
) -> dict[str, Any]:
    actor = require_actor(actor)
    condition = require_int_range(condition, "condition", 0, 9)
    note = require_text(note, "note", max_length=500)
    with store.transaction():
        finding = store.require_row("findings", finding_id, "finding")
        store.conn.execute(
            "UPDATE findings SET condition = ?, note = ? WHERE id = ?",
            (condition, note, finding_id),
        )
        store.audit(
            actor,
            "amend",
            "finding",
            finding_id,
            f"{finding['condition']} -> {condition}",
        )
        return store.require_row("findings", finding_id, "finding")


def list_findings(store: Store, inspection_id: int) -> list[dict[str, Any]]:
    store.require_row("inspections", inspection_id, "inspection")
    return store.fetch_all(
        """
        SELECT f.*, e.kind AS element_kind, s.number AS span_number
        FROM findings f
        JOIN elements e ON e.id = f.element_id
        JOIN spans s ON s.id = e.span_id
        WHERE f.inspection_id = ?
        ORDER BY f.condition, s.number, e.kind
        """,
        (inspection_id,),
    )


def worst_elements(store: Store, *, limit: int = 20) -> list[dict[str, Any]]:
    """Elements whose latest finding is poorest, across the network."""
    if limit < 1 or limit > 200:
        raise ValidationError("limit must be between 1 and 200")
    return store.fetch_all(
        """
        SELECT f.element_id, f.condition, e.kind AS element_kind,
               b.code AS bridge_code, i.completed_on
        FROM findings f
        JOIN elements e ON e.id = f.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        JOIN inspections i ON i.id = f.inspection_id
        WHERE f.id = (
            SELECT f2.id FROM findings f2
            WHERE f2.element_id = f.element_id
            ORDER BY f2.id DESC LIMIT 1
        )
        ORDER BY f.condition, b.code
        LIMIT ?
        """,
        (limit,),
    )
