"""Bridge register: the asset every other record hangs from."""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark.errors import ConflictError, NotFoundError, StateError
from spanmark.store import Store, utc_now
from spanmark.validation import (
    require_actor,
    require_choice,
    require_code,
    require_int_range,
    require_positive,
    require_text,
)

BRIDGE_STATUSES = ("open", "restricted", "closed", "retired")
# Retired is terminal: a retired bridge leaves the inspection programme,
# so reopening one would silently resurrect obligations nobody scheduled.
STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("restricted", "closed", "retired"),
    "restricted": ("open", "closed", "retired"),
    "closed": ("restricted", "open", "retired"),
    "retired": (),
}


def create_bridge(
    store: Store,
    *,
    actor: str,
    code: str,
    name: str,
    route: str,
    crossing: str,
    year_built: int,
    length_m: float,
    width_m: float,
    lanes: int,
    owner: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    values = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "route": require_text(route, "route", max_length=80),
        "crossing": require_text(crossing, "crossing"),
        "year_built": require_int_range(year_built, "year_built", 1700, 2100),
        "length_m": require_positive(length_m, "length_m"),
        "width_m": require_positive(width_m, "width_m", max_value=200.0),
        "lanes": require_int_range(lanes, "lanes", 1, 20),
        "owner": require_text(owner, "owner"),
        "status": "open",
        "created_at": utc_now(),
    }
    with store.transaction():
        try:
            bridge_id = store.insert("bridges", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"bridge code {values['code']} already exists") from None
        store.audit(actor, "create", "bridge", bridge_id, str(values["code"]))
        return store.require_row("bridges", bridge_id, "bridge")


def get_bridge(store: Store, bridge_id: int) -> dict[str, Any]:
    return store.require_row("bridges", bridge_id, "bridge")


def get_bridge_by_code(store: Store, code: str) -> dict[str, Any]:
    row = store.fetch_one("SELECT * FROM bridges WHERE code = ?", (require_code(code),))
    if row is None:
        raise NotFoundError(f"bridge {code} not found")
    return row


def list_bridges(
    store: Store, *, status: str | None = None, search: str | None = None
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", BRIDGE_STATUSES)
    pattern = None
    if search is not None:
        # Escape LIKE wildcards so a search for "50%" cannot match everything.
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
    return store.fetch_all(
        """
        SELECT * FROM bridges
        WHERE (? IS NULL OR status = ?)
          AND (? IS NULL OR name LIKE ? ESCAPE '\\' OR code LIKE ? ESCAPE '\\'
               OR route LIKE ? ESCAPE '\\')
        ORDER BY code
        """,
        (status, status, pattern, pattern, pattern, pattern),
    )


def set_bridge_status(store: Store, *, actor: str, bridge_id: int, status: str) -> dict[str, Any]:
    actor = require_actor(actor)
    require_choice(status, "status", BRIDGE_STATUSES)
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id, "bridge")
        current = str(bridge["status"])
        if status == current:
            raise StateError(f"bridge is already {status}")
        if status not in STATUS_TRANSITIONS[current]:
            raise StateError(f"bridge cannot move from {current} to {status}")
        if status == "retired":
            open_work = store.fetch_one(
                "SELECT COUNT(*) AS n FROM work_orders WHERE bridge_id = ? "
                "AND status IN ('approved', 'scheduled', 'in_progress')",
                (bridge_id,),
            )
            if open_work is not None and int(open_work["n"]) > 0:
                raise StateError("bridge has open work orders and cannot retire")
        store.conn.execute("UPDATE bridges SET status = ? WHERE id = ?", (status, bridge_id))
        store.audit(actor, "status", "bridge", bridge_id, f"{current} -> {status}")
        return store.require_row("bridges", bridge_id, "bridge")
