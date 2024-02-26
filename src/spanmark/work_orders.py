"""Work orders: planned maintenance against a budget.

Approval is the financial commitment point: the estimate must fit the
budget's remaining money, re-read inside the transaction so two
approvals cannot both spend the same remainder.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark import budgets, contractors
from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_actor,
    require_cents,
    require_choice,
    require_code,
    require_text,
)

PRIORITIES = ("emergency", "high", "normal", "low")
WORK_STATUSES = ("draft", "approved", "scheduled", "in_progress", "completed", "cancelled")
WORK_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("approved", "cancelled"),
    "approved": ("scheduled", "cancelled"),
    "scheduled": ("in_progress", "cancelled"),
    "in_progress": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}


def create_work_order(
    store: Store,
    *,
    actor: str,
    code: str,
    bridge_id: int,
    title: str,
    priority: str,
    estimated_cents: int,
    defect_id: int | None = None,
    budget_id: int | None = None,
    planned_start: str | None = None,
    planned_end: str | None = None,
) -> dict[str, Any]:
    actor = require_actor(actor)
    start = parse_date(planned_start, "planned_start") if planned_start else None
    end = parse_date(planned_end, "planned_end") if planned_end else None
    if start is not None and end is not None and end < start:
        raise ValidationError("planned_end must not be before planned_start")
    values: dict[str, Any] = {
        "code": require_code(code),
        "bridge_id": bridge_id,
        "defect_id": defect_id,
        "contractor_id": None,
        "budget_id": budget_id,
        "title": require_text(title, "title"),
        "priority": require_choice(priority, "priority", PRIORITIES),
        "status": "draft",
        "estimated_cents": require_cents(estimated_cents, "estimated_cents", allow_zero=False),
        "actual_cents": None,
        "planned_start": start.isoformat() if start else None,
        "planned_end": end.isoformat() if end else None,
        "completed_on": None,
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        if budget_id is not None:
            store.require_row("budgets", budget_id, "budget")
        if defect_id is not None:
            defect = store.require_row("defects", defect_id, "defect")
            owner = store.fetch_one(
                "SELECT s.bridge_id AS bridge_id FROM elements e "
                "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
                (int(defect["element_id"]),),
            )
            if owner is None or int(owner["bridge_id"]) != bridge_id:
                raise ValidationError("defect belongs to a different bridge")
        try:
            order_id = store.insert("work_orders", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"work order code {values['code']} already exists") from None
        store.audit(actor, "create", "work_order", order_id, str(values["code"]))
        return store.require_row("work_orders", order_id, "work order")


def _move(store: Store, order: dict[str, Any], target: str) -> None:
    current = str(order["status"])
    if target not in WORK_TRANSITIONS[current]:
        raise StateError(f"work order cannot move from {current} to {target}")


def approve_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        order = store.require_row("work_orders", order_id, "work order")
        _move(store, order, "approved")
        if order["budget_id"] is not None:
            remaining = budgets.remaining_cents(store, int(order["budget_id"]))
            if int(order["estimated_cents"]) > remaining:
                raise ValidationError(f"estimate exceeds the budget remaining ({remaining} cents)")
        store.conn.execute("UPDATE work_orders SET status = 'approved' WHERE id = ?", (order_id,))
        if order["defect_id"] is not None:
            store.conn.execute(
                "UPDATE defects SET status = 'repair_planned' "
                "WHERE id = ? AND status IN ('open', 'monitor')",
                (int(order["defect_id"]),),
            )
        store.audit(actor, "approve", "work_order", order_id, "")
        return store.require_row("work_orders", order_id, "work order")


def assign_contractor(
    store: Store, *, actor: str, order_id: int, contractor_id: int, start_on: str
) -> dict[str, Any]:
    actor = require_actor(actor)
    start = parse_date(start_on, "start_on")
    with store.transaction():
        order = store.require_row("work_orders", order_id, "work order")
        if order["status"] not in ("approved", "scheduled"):
            raise StateError("only approved or scheduled work can be assigned")
        contractors.require_assignable(store, contractor_id, start)
        store.conn.execute(
            "UPDATE work_orders SET contractor_id = ?, planned_start = ?, "
            "status = 'scheduled' WHERE id = ?",
            (contractor_id, start.isoformat(), order_id),
        )
        store.audit(actor, "assign", "work_order", order_id, f"contractor {contractor_id}")
        return store.require_row("work_orders", order_id, "work order")


def start_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        order = store.require_row("work_orders", order_id, "work order")
        _move(store, order, "in_progress")
        if order["contractor_id"] is None:
            raise StateError("work order has no contractor assigned")
        store.conn.execute(
            "UPDATE work_orders SET status = 'in_progress' WHERE id = ?", (order_id,)
        )
        store.audit(actor, "start", "work_order", order_id, "")
        return store.require_row("work_orders", order_id, "work order")


def complete_work_order(
    store: Store,
    *,
    actor: str,
    order_id: int,
    actual_cents: int,
    completed_on: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    actual = require_cents(actual_cents, "actual_cents")
    completed = parse_date(completed_on, "completed_on")
    with store.transaction():
        order = store.require_row("work_orders", order_id, "work order")
        _move(store, order, "completed")
        if order["planned_start"] is not None and completed < parse_date(
            str(order["planned_start"]), "planned_start"
        ):
            raise ValidationError("completed_on must not be before planned_start")
        store.conn.execute(
            "UPDATE work_orders SET status = 'completed', actual_cents = ?, "
            "completed_on = ? WHERE id = ?",
            (actual, completed.isoformat(), order_id),
        )
        if order["defect_id"] is not None:
            store.conn.execute(
                "UPDATE defects SET status = 'repaired' WHERE id = ? AND status = 'repair_planned'",
                (int(order["defect_id"]),),
            )
        store.audit(actor, "complete", "work_order", order_id, f"actual {actual}")
        return store.require_row("work_orders", order_id, "work order")


def cancel_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        order = store.require_row("work_orders", order_id, "work order")
        _move(store, order, "cancelled")
        store.conn.execute("UPDATE work_orders SET status = 'cancelled' WHERE id = ?", (order_id,))
        if order["defect_id"] is not None:
            # Cancelling the repair returns the defect to the open backlog;
            # it must not stay "planned" behind work that will never run.
            store.conn.execute(
                "UPDATE defects SET status = 'open' WHERE id = ? AND status = 'repair_planned'",
                (int(order["defect_id"]),),
            )
        store.audit(actor, "cancel", "work_order", order_id, "")
        return store.require_row("work_orders", order_id, "work order")


def list_work_orders(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", WORK_STATUSES)
    if priority is not None:
        require_choice(priority, "priority", PRIORITIES)
    return store.fetch_all(
        """
        SELECT w.*, b.code AS bridge_code, c.code AS contractor_code
        FROM work_orders w
        JOIN bridges b ON b.id = w.bridge_id
        LEFT JOIN contractors c ON c.id = w.contractor_id
        WHERE (? IS NULL OR w.bridge_id = ?)
          AND (? IS NULL OR w.status = ?)
          AND (? IS NULL OR w.priority = ?)
        ORDER BY CASE w.priority
                   WHEN 'emergency' THEN 0 WHEN 'high' THEN 1
                   WHEN 'normal' THEN 2 ELSE 3 END,
                 w.planned_start, w.id
        """,
        (bridge_id, bridge_id, status, status, priority, priority),
    )
