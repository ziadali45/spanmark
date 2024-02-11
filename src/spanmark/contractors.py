"""Contractors who carry out maintenance work.

A contractor may only be assigned work that starts while their insurance
is in force; that check lives here so work orders and any future caller
share one definition of "insured".
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_actor, require_code, require_text


def create_contractor(
    store: Store,
    *,
    actor: str,
    code: str,
    name: str,
    licence: str,
    insurance_expiry: str,
) -> dict[str, Any]:
    actor = require_actor(actor)
    values: dict[str, Any] = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "licence": require_text(licence, "licence", max_length=80),
        "insurance_expiry": parse_date(insurance_expiry, "insurance_expiry").isoformat(),
        "active": 1,
    }
    with store.transaction():
        try:
            contractor_id = store.insert("contractors", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"contractor code {values['code']} already exists") from None
        store.audit(actor, "create", "contractor", contractor_id, str(values["code"]))
        return store.require_row("contractors", contractor_id, "contractor")


def list_contractors(store: Store, *, active_only: bool = False) -> list[dict[str, Any]]:
    return store.fetch_all(
        "SELECT * FROM contractors WHERE (? = 0 OR active = 1) ORDER BY code",
        (1 if active_only else 0,),
    )


def set_contractor_active(
    store: Store, *, actor: str, contractor_id: int, active: bool
) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        contractor = store.require_row("contractors", contractor_id, "contractor")
        if bool(contractor["active"]) == active:
            raise ValidationError(f"contractor is already {'active' if active else 'inactive'}")
        store.conn.execute(
            "UPDATE contractors SET active = ? WHERE id = ?",
            (1 if active else 0, contractor_id),
        )
        store.audit(actor, "active" if active else "inactive", "contractor", contractor_id, "")
        return store.require_row("contractors", contractor_id, "contractor")


def require_assignable(store: Store, contractor_id: int, start: date) -> dict[str, Any]:
    """Return the contractor if they may start work on ``start``."""
    contractor = store.require_row("contractors", contractor_id, "contractor")
    if not contractor["active"]:
        raise ValidationError(f"contractor {contractor['code']} is inactive")
    expiry = date.fromisoformat(str(contractor["insurance_expiry"]))
    if expiry < start:
        raise ValidationError(
            f"contractor {contractor['code']} insurance expired on {expiry.isoformat()}"
        )
    return contractor
