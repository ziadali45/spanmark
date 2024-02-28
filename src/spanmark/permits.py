"""Overweight crossing permits checked against the load rating.

A permit may exceed the posted limit only while a current rating
covers the gross weight at operating level; without a current rating
there is no engineering basis for the crossing, so it is refused.
The fee scales with excess weight over the posted limit.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark import ratings
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import (
    parse_date,
    require_actor,
    require_choice,
    require_code,
    require_positive,
    require_text,
)

PERMIT_STATUSES = ("issued", "used", "expired", "revoked")
PERMIT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "issued": ("used", "expired", "revoked"),
    "used": (),
    "expired": (),
    "revoked": (),
}
BASE_FEE_CENTS = 2500
PER_TONNE_CENTS = 400


def fee_cents(gross_t: float, posted_t: float | None) -> int:
    if posted_t is None or gross_t <= posted_t:
        return BASE_FEE_CENTS
    excess = gross_t - posted_t
    # Whole tonnes or part thereof above the posting.
    whole = int(excess) + (1 if excess > int(excess) else 0)
    return BASE_FEE_CENTS + whole * PER_TONNE_CENTS


def issue_permit(
    store: Store,
    *,
    actor: str,
    code: str,
    bridge_id: int,
    vehicle: str,
    gross_t: float,
    axle_t: float,
    valid_from: str,
    valid_to: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    gross = require_positive(gross_t, "gross_t", max_value=500.0)
    axle = require_positive(axle_t, "axle_t", max_value=100.0)
    if axle > gross:
        raise ValidationError("axle_t must not exceed gross_t")
    start = parse_date(valid_from, "valid_from")
    end = parse_date(valid_to, "valid_to")
    if end < start:
        raise ValidationError("valid_to must not be before valid_from")
    if (end - start).days > 90:
        raise ValidationError("a permit may span at most 90 days")
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id, "bridge")
        if bridge["status"] in ("closed", "retired"):
            raise ValidationError(f"bridge is {bridge['status']}; no permits")
        rating = ratings.current_rating(store, bridge_id, as_of=start.isoformat())
        if rating is None:
            raise ValidationError("no current load rating covers this crossing")
        if gross > float(rating["operating_t"]):
            raise ValidationError(f"gross_t exceeds operating rating {rating['operating_t']} t")
        posted = rating["posted_t"]
        values: dict[str, Any] = {
            "code": require_code(code),
            "bridge_id": bridge_id,
            "vehicle": require_text(vehicle, "vehicle", max_length=80),
            "gross_t": gross,
            "axle_t": axle,
            "valid_from": start.isoformat(),
            "valid_to": end.isoformat(),
            "status": "issued",
            "fee_cents": fee_cents(gross, float(posted) if posted is not None else None),
        }
        try:
            permit_id = store.insert("permits", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"permit code {values['code']} already exists") from None
        store.audit(actor, "issue", "permit", permit_id, str(values["code"]))
        return store.require_row("permits", permit_id, "permit")


def transition_permit(store: Store, *, actor: str, permit_id: int, status: str) -> dict[str, Any]:
    actor = require_actor(actor)
    require_choice(status, "status", PERMIT_STATUSES)
    with store.transaction():
        permit = store.require_row("permits", permit_id, "permit")
        current = str(permit["status"])
        require_transition(PERMIT_TRANSITIONS, label="permit", current=current, target=status)
        store.conn.execute("UPDATE permits SET status = ? WHERE id = ?", (status, permit_id))
        store.audit(actor, "status", "permit", permit_id, f"{current} -> {status}")
        return store.require_row("permits", permit_id, "permit")


def list_permits(
    store: Store, *, bridge_id: int | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    if status is not None:
        require_choice(status, "status", PERMIT_STATUSES)
    return store.fetch_all(
        """
        SELECT p.*, b.code AS bridge_code FROM permits p
        JOIN bridges b ON b.id = p.bridge_id
        WHERE (? IS NULL OR p.bridge_id = ?) AND (? IS NULL OR p.status = ?)
        ORDER BY p.valid_from, p.id
        """,
        (bridge_id, bridge_id, status, status),
    )
