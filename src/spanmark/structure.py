"""Spans and elements: the physical decomposition of a bridge.

Element condition is recorded as quantities in four condition states
(cs1 good .. cs4 severe). The states must sum to the element quantity:
an element whose states do not add up is a data error, not a rounding
opportunity, because deterioration reporting divides by that quantity.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    require_actor,
    require_choice,
    require_int_range,
    require_positive,
)

STRUCTURE_TYPES = ("beam", "truss", "arch", "cable_stayed", "suspension", "slab", "culvert")
MATERIALS = ("steel", "concrete", "prestressed_concrete", "timber", "masonry", "composite")
ELEMENT_KINDS = (
    "deck",
    "girder",
    "bearing",
    "pier",
    "abutment",
    "expansion_joint",
    "railing",
    "cable",
    "hanger",
    "foundation",
    "approach_slab",
    "drainage",
)
ELEMENT_UNITS = ("each", "m", "m2", "m3")


def add_span(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    number: int,
    length_m: float,
    structure_type: str,
    material: str,
    clearance_m: float,
) -> dict[str, Any]:
    actor = require_actor(actor)
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "number": require_int_range(number, "number", 1, 500),
        "length_m": require_positive(length_m, "length_m"),
        "structure_type": require_choice(structure_type, "structure_type", STRUCTURE_TYPES),
        "material": require_choice(material, "material", MATERIALS),
        "clearance_m": require_positive(clearance_m, "clearance_m", max_value=500.0),
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id, "bridge")
        if bridge["status"] == "retired":
            raise ValidationError("cannot add a span to a retired bridge")
        total = store.fetch_one(
            "SELECT COALESCE(SUM(length_m), 0) AS total FROM spans WHERE bridge_id = ?",
            (bridge_id,),
        )
        existing = float(total["total"]) if total is not None else 0.0
        # Span lengths may fall short of the bridge length (approaches),
        # but they can never exceed it.
        if existing + values["length_m"] > float(bridge["length_m"]) + 1e-9:
            raise ValidationError("span lengths would exceed the bridge length")
        try:
            span_id = store.insert("spans", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"span {number} already exists on this bridge") from None
        store.audit(actor, "create", "span", span_id, f"bridge {bridge_id} span {number}")
        return store.require_row("spans", span_id, "span")


def list_spans(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_all("SELECT * FROM spans WHERE bridge_id = ? ORDER BY number", (bridge_id,))


def _check_condition_quantities(
    quantity: float, cs1: float, cs2: float, cs3: float, cs4: float
) -> None:
    for label, value in (("cs1", cs1), ("cs2", cs2), ("cs3", cs3), ("cs4", cs4)):
        if value < 0:
            raise ValidationError(f"{label} must not be negative")
    if abs((cs1 + cs2 + cs3 + cs4) - quantity) > 1e-6:
        raise ValidationError("condition states cs1..cs4 must sum to the element quantity")


def add_element(
    store: Store,
    *,
    actor: str,
    span_id: int,
    kind: str,
    quantity: float,
    unit: str,
    cs1: float,
    cs2: float,
    cs3: float,
    cs4: float,
) -> dict[str, Any]:
    actor = require_actor(actor)
    quantity = require_positive(quantity, "quantity")
    _check_condition_quantities(quantity, cs1, cs2, cs3, cs4)
    values = {
        "span_id": span_id,
        "kind": require_choice(kind, "kind", ELEMENT_KINDS),
        "quantity": quantity,
        "unit": require_choice(unit, "unit", ELEMENT_UNITS),
        "cs1": cs1,
        "cs2": cs2,
        "cs3": cs3,
        "cs4": cs4,
    }
    with store.transaction():
        store.require_row("spans", span_id, "span")
        try:
            element_id = store.insert("elements", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"element {kind} already exists on this span") from None
        store.audit(actor, "create", "element", element_id, f"span {span_id} {kind}")
        return store.require_row("elements", element_id, "element")


def update_element_condition(
    store: Store,
    *,
    actor: str,
    element_id: int,
    cs1: float,
    cs2: float,
    cs3: float,
    cs4: float,
) -> dict[str, Any]:
    actor = require_actor(actor)
    with store.transaction():
        element = store.require_row("elements", element_id, "element")
        _check_condition_quantities(float(element["quantity"]), cs1, cs2, cs3, cs4)
        store.conn.execute(
            "UPDATE elements SET cs1 = ?, cs2 = ?, cs3 = ?, cs4 = ? WHERE id = ?",
            (cs1, cs2, cs3, cs4, element_id),
        )
        store.audit(actor, "condition", "element", element_id, f"cs4={cs4:g}")
        return store.require_row("elements", element_id, "element")


def list_elements(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_all(
        """
        SELECT e.*, s.number AS span_number
        FROM elements e JOIN spans s ON s.id = e.span_id
        WHERE s.bridge_id = ?
        ORDER BY s.number, e.kind
        """,
        (bridge_id,),
    )
