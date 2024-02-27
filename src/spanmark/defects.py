"""Defects found on elements, tracked from discovery to repair."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import (
    parse_date,
    require_actor,
    require_cents,
    require_choice,
    require_int_range,
    require_text,
)

DEFECT_CATEGORIES = (
    "crack",
    "corrosion",
    "section_loss",
    "scour",
    "spall",
    "deformation",
    "bearing_failure",
    "joint_failure",
    "coating_failure",
    "other",
)
DEFECT_STATUSES = ("open", "monitor", "repair_planned", "repaired", "closed")
# Severity 1 is most urgent. A defect may only close after repair, or
# after monitoring shows it stable; open defects cannot vanish.
DEFECT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("monitor", "repair_planned"),
    "monitor": ("open", "repair_planned", "closed"),
    "repair_planned": ("open", "repaired"),
    "repaired": ("closed", "open"),
    "closed": (),
}


def report_defect(
    store: Store,
    *,
    actor: str,
    element_id: int,
    category: str,
    severity: int,
    discovered_on: str,
    description: str,
    estimated_cost_cents: int = 0,
    inspection_id: int | None = None,
) -> dict[str, Any]:
    actor = require_actor(actor)
    values: dict[str, Any] = {
        "element_id": element_id,
        "inspection_id": inspection_id,
        "category": require_choice(category, "category", DEFECT_CATEGORIES),
        "severity": require_int_range(severity, "severity", 1, 4),
        "status": "open",
        "discovered_on": parse_date(discovered_on, "discovered_on").isoformat(),
        "description": require_text(description, "description", max_length=500),
        "estimated_cost_cents": require_cents(estimated_cost_cents, "estimated_cost_cents"),
    }
    with store.transaction():
        store.require_row("elements", element_id, "element")
        if inspection_id is not None:
            inspection = store.require_row("inspections", inspection_id, "inspection")
            owner = store.fetch_one(
                "SELECT s.bridge_id AS bridge_id FROM elements e "
                "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
                (element_id,),
            )
            if owner is None or int(owner["bridge_id"]) != int(inspection["bridge_id"]):
                raise ValidationError("inspection belongs to a different bridge")
        defect_id = store.insert("defects", values)
        store.audit(actor, "report", "defect", defect_id, f"severity {severity}")
        return store.require_row("defects", defect_id, "defect")


def transition_defect(store: Store, *, actor: str, defect_id: int, status: str) -> dict[str, Any]:
    actor = require_actor(actor)
    require_choice(status, "status", DEFECT_STATUSES)
    with store.transaction():
        defect = store.require_row("defects", defect_id, "defect")
        current = str(defect["status"])
        require_transition(DEFECT_TRANSITIONS, label="defect", current=current, target=status)
        store.conn.execute("UPDATE defects SET status = ? WHERE id = ?", (status, defect_id))
        store.audit(actor, "status", "defect", defect_id, f"{current} -> {status}")
        return store.require_row("defects", defect_id, "defect")


def list_defects(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    max_severity: int | None = None,
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", DEFECT_STATUSES)
    if max_severity is not None:
        require_int_range(max_severity, "max_severity", 1, 4)
    return store.fetch_all(
        """
        SELECT d.*, e.kind AS element_kind, s.number AS span_number,
               b.code AS bridge_code
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE (? IS NULL OR b.id = ?)
          AND (? IS NULL OR d.status = ?)
          AND (? IS NULL OR d.severity <= ?)
        ORDER BY d.severity, d.discovered_on, d.id
        """,
        (bridge_id, bridge_id, status, status, max_severity, max_severity),
    )
