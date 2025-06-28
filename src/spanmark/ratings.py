"""Load ratings: how much weight a bridge may legally carry.

Inventory rating is the load that can cross indefinitely, operating
rating the occasional heavier load, and the posted limit what signs
actually say. The three must nest: posted <= operating, and inventory
<= operating, or the posting contradicts the engineering.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_below,
    require_choice,
    require_count,
    require_positive,
    require_text,
    require_window,
)

RATING_METHODS = ("lrfd", "lfr", "asr", "engineering_judgement")


def record_rating(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    method: str,
    inventory_t: float,
    operating_t: float,
    engineer: str,
    effective_on: str,
    expires_on: str,
    posted_t: float | None = None,
) -> dict[str, Any]:
    inventory = require_positive(inventory_t, "inventory_t", max_value=1000.0)
    operating = require_positive(operating_t, "operating_t", max_value=1000.0)
    require_below(inventory, "inventory_t", operating, "operating_t", allow_equal=True)
    posted = None
    if posted_t is not None:
        posted = require_positive(posted_t, "posted_t", max_value=1000.0)
        require_below(posted, "posted_t", operating, "operating_t", allow_equal=True)
    effective, expires = require_window(
        effective_on,
        expires_on,
        start_field="effective_on",
        end_field="expires_on",
        strict=True,
    )
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "method": require_choice(method, "method", RATING_METHODS),
        "inventory_t": inventory,
        "operating_t": operating,
        "posted_t": posted,
        "engineer": require_text(engineer, "engineer", max_length=120),
        "effective_on": effective.isoformat(),
        "expires_on": expires.isoformat(),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        detail = f"posted {posted}"
        return store.create_row("load_ratings", values, actor, "load_rating", detail, "record")


def current_rating(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any] | None:
    """The rating in force on a date: latest effective, not yet expired."""
    store.require_row("bridges", bridge_id)
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_one(
        """
        SELECT * FROM load_ratings
        WHERE bridge_id = ? AND effective_on <= ? AND expires_on >= ?
        ORDER BY effective_on DESC, id DESC LIMIT 1
        """,
        (bridge_id, day, day),
    )


def list_ratings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("load_ratings", bridge_id, "effective_on DESC, id DESC")


def expiring_ratings(store: Store, *, as_of: str, within_days: int = 90) -> list[dict[str, Any]]:
    window = require_count(within_days, "within_days", max_count=36_500, min_count=0)
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT r.*, b.code AS bridge_code,
               CAST(julianday(r.expires_on) - julianday(?) AS INTEGER) AS days_left
        FROM load_ratings r JOIN bridges b ON b.id = r.bridge_id
        WHERE r.expires_on >= ? AND r.expires_on <= date(?, '+' || ? || ' days')
          AND r.id = (
              SELECT r2.id FROM load_ratings r2
              WHERE r2.bridge_id = r.bridge_id AND r2.effective_on <= ?
              ORDER BY r2.effective_on DESC, r2.id DESC LIMIT 1
          )
        ORDER BY r.expires_on, r.id
        """,
        (day, day, day, window, day),
    )
