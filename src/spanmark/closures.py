"""Road closures over a bridge: full, partial, and lane closures.

Two full closures of the same bridge may not overlap, and a full
closure may not overlap any other closure kind either -- traffic is
either stopped or it is not. Partial and lane closures may overlap
each other, since they describe different restrictions.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import parse_date, require_actor, require_choice, require_text

CLOSURE_KINDS = ("full", "partial", "lane")
CLOSURE_STATUSES = ("planned", "active", "lifted", "cancelled")
CLOSURE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "planned": ("active", "cancelled"),
    "active": ("lifted",),
    "lifted": (),
    "cancelled": (),
}


def plan_closure(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    starts_on: str,
    ends_on: str,
    reason: str,
    detour: str = "",
) -> dict[str, Any]:
    actor = require_actor(actor)
    kind = require_choice(kind, "kind", CLOSURE_KINDS)
    starts = parse_date(starts_on, "starts_on")
    ends = parse_date(ends_on, "ends_on")
    if ends < starts:
        raise ValidationError("ends_on must not be before starts_on")
    if kind == "full" and not detour.strip():
        raise ValidationError("a full closure requires a detour description")
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": kind,
        "starts_on": starts.isoformat(),
        "ends_on": ends.isoformat(),
        "reason": require_text(reason, "reason"),
        "detour": detour.strip(),
        "status": "planned",
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id, "bridge")
        if bridge["status"] == "retired":
            raise ValidationError("cannot close a retired bridge")
        clash = store.fetch_one(
            """
            SELECT id, kind FROM closures
            WHERE bridge_id = ? AND status IN ('planned', 'active')
              AND starts_on <= ? AND ends_on >= ?
              AND (? = 'full' OR kind = 'full')
            ORDER BY id LIMIT 1
            """,
            (bridge_id, ends.isoformat(), starts.isoformat(), kind),
        )
        if clash is not None:
            raise ConflictError(f"closure overlaps existing {clash['kind']} closure {clash['id']}")
        closure_id = store.insert("closures", values)
        store.audit(actor, "plan", "closure", closure_id, kind)
        return store.require_row("closures", closure_id, "closure")


def transition_closure(store: Store, *, actor: str, closure_id: int, status: str) -> dict[str, Any]:
    actor = require_actor(actor)
    require_choice(status, "status", CLOSURE_STATUSES)
    with store.transaction():
        closure = store.require_row("closures", closure_id, "closure")
        current = str(closure["status"])
        require_transition(CLOSURE_TRANSITIONS, label="closure", current=current, target=status)
        store.conn.execute("UPDATE closures SET status = ? WHERE id = ?", (status, closure_id))
        if status == "active" and closure["kind"] == "full":
            store.conn.execute(
                "UPDATE bridges SET status = 'closed' WHERE id = ? AND status != 'retired'",
                (int(closure["bridge_id"]),),
            )
        if status == "lifted" and closure["kind"] == "full":
            store.conn.execute(
                "UPDATE bridges SET status = 'restricted' WHERE id = ? AND status = 'closed'",
                (int(closure["bridge_id"]),),
            )
        store.audit(actor, "status", "closure", closure_id, f"{current} -> {status}")
        return store.require_row("closures", closure_id, "closure")


def list_closures(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    on_date: str | None = None,
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", CLOSURE_STATUSES)
    day = parse_date(on_date, "on_date").isoformat() if on_date else None
    return store.fetch_all(
        """
        SELECT c.*, b.code AS bridge_code FROM closures c
        JOIN bridges b ON b.id = c.bridge_id
        WHERE (? IS NULL OR c.bridge_id = ?)
          AND (? IS NULL OR c.status = ?)
          AND (? IS NULL OR (c.starts_on <= ? AND c.ends_on >= ?))
        ORDER BY c.starts_on, c.id
        """,
        (bridge_id, bridge_id, status, status, day, day, day),
    )
