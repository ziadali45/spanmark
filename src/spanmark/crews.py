"""In-house maintenance crews and their bookings.

A crew cannot be double-booked: overlapping active bookings for the
same crew conflict, checked inside the transaction. Bookings attach
to work orders that are approved or later, so crew time is never
reserved against work nobody has authorised.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import (
    parse_date,
    require_actor,
    require_choice,
    require_code,
    require_int_range,
    require_text,
)

BOOKING_STATUSES = ("booked", "done", "cancelled")
BOOKING_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "booked": ("done", "cancelled"),
    "done": (),
    "cancelled": (),
}


def create_crew(
    store: Store, *, actor: str, code: str, name: str, size: int, home_base: str
) -> dict[str, Any]:
    actor = require_actor(actor)
    values: dict[str, Any] = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "size": require_int_range(size, "size", 1, 100),
        "home_base": require_text(home_base, "home_base"),
        "active": 1,
    }
    with store.transaction():
        try:
            crew_id = store.insert("crews", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"crew code {values['code']} already exists") from None
        store.audit(actor, "create", "crew", crew_id, str(values["code"]))
        return store.require_row("crews", crew_id, "crew")


def book_crew(
    store: Store,
    *,
    actor: str,
    crew_id: int,
    work_order_id: int,
    starts_on: str,
    ends_on: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    starts = parse_date(starts_on, "starts_on")
    ends = parse_date(ends_on, "ends_on")
    if ends < starts:
        raise ValidationError("ends_on must not be before starts_on")
    with store.transaction():
        crew = store.require_row("crews", crew_id, "crew")
        if not crew["active"]:
            raise ValidationError(f"crew {crew['code']} is inactive")
        order = store.require_row("work_orders", work_order_id, "work order")
        if order["status"] in ("draft", "completed", "cancelled"):
            raise StateError(f"work order is {order['status']}; cannot book a crew")
        clash = store.fetch_one(
            """
            SELECT id FROM crew_bookings
            WHERE crew_id = ? AND status = 'booked'
              AND starts_on <= ? AND ends_on >= ?
            ORDER BY id LIMIT 1
            """,
            (crew_id, ends.isoformat(), starts.isoformat()),
        )
        if clash is not None:
            raise ConflictError(f"crew already booked in booking {clash['id']}")
        booking_id = store.insert(
            "crew_bookings",
            {
                "crew_id": crew_id,
                "work_order_id": work_order_id,
                "starts_on": starts.isoformat(),
                "ends_on": ends.isoformat(),
                "status": "booked",
            },
        )
        store.audit(actor, "book", "crew_booking", booking_id, f"crew {crew_id}")
        return store.require_row("crew_bookings", booking_id, "crew booking")


def transition_booking(store: Store, *, actor: str, booking_id: int, status: str) -> dict[str, Any]:
    actor = require_actor(actor)
    require_choice(status, "status", BOOKING_STATUSES)
    with store.transaction():
        booking = store.require_row("crew_bookings", booking_id, "crew booking")
        current = str(booking["status"])
        require_transition(BOOKING_TRANSITIONS, label="booking", current=current, target=status)
        store.conn.execute("UPDATE crew_bookings SET status = ? WHERE id = ?", (status, booking_id))
        store.audit(actor, "status", "crew_booking", booking_id, f"{current} -> {status}")
        return store.require_row("crew_bookings", booking_id, "crew booking")


def crew_schedule(
    store: Store, crew_id: int, *, starts_on: str, ends_on: str
) -> list[dict[str, Any]]:
    store.require_row("crews", crew_id, "crew")
    starts = parse_date(starts_on, "starts_on").isoformat()
    ends = parse_date(ends_on, "ends_on").isoformat()
    return store.fetch_all(
        """
        SELECT bk.*, w.code AS work_code, b.code AS bridge_code
        FROM crew_bookings bk
        JOIN work_orders w ON w.id = bk.work_order_id
        JOIN bridges b ON b.id = w.bridge_id
        WHERE bk.crew_id = ? AND bk.starts_on <= ? AND bk.ends_on >= ?
        ORDER BY bk.starts_on, bk.id
        """,
        (crew_id, ends, starts),
    )


def list_crews(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT c.*, COUNT(bk.id) AS bookings
        FROM crews c LEFT JOIN crew_bookings bk ON bk.crew_id = c.id
        GROUP BY c.id ORDER BY c.code
        """
    )
