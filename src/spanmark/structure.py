"""Spans and elements: the physical decomposition of a bridge.

Element condition is recorded as quantities in four condition states
(cs1 good .. cs4 severe). The states must sum to the element quantity:
an element whose states do not add up is a data error, not a rounding
opportunity, because deterioration reporting divides by that quantity.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    state_result,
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
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "number": require_int_range(number, "number", 1, 500),
        "length_m": require_positive(length_m, "length_m"),
        "structure_type": require_choice(structure_type, "structure_type", STRUCTURE_TYPES),
        "material": require_choice(material, "material", MATERIALS),
        "clearance_m": require_positive(clearance_m, "clearance_m", max_value=500.0),
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id)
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
        detail = f"bridge {bridge_id} span {number}"
        conflict = f"span {number} already exists on this bridge"
        return store.create_unique("spans", values, actor, "span", detail, conflict)


def list_spans(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.rows("spans", "number", "bridge_id = ?", (bridge_id,))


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
        store.require_row("spans", span_id)
        detail = f"span {span_id} {kind}"
        conflict = f"element {kind} already exists on this span"
        return store.create_unique("elements", values, actor, "element", detail, conflict)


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
    with store.transaction():
        element = store.require_row("elements", element_id)
        _check_condition_quantities(float(element["quantity"]), cs1, cs2, cs3, cs4)
        values = {"cs1": cs1, "cs2": cs2, "cs3": cs3, "cs4": cs4}
        detail = f"cs4={cs4:g}"
        return store.update_row(
            "elements", element_id, values, actor, "element", detail, "condition"
        )


def list_elements(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.fetch_all(
        """
        SELECT e.*, s.number AS span_number
        FROM elements e JOIN spans s ON s.id = e.span_id
        WHERE s.bridge_id = ?
        ORDER BY s.number, e.kind
        """,
        (bridge_id,),
    )


def condition_state_balance(
    *,
    cs1_share: float,
    cs2_share: float,
    cs3_share: float,
    cs4_share: float,
    previous_cs4_share: float,
) -> dict[str, Any]:
    """The shape of an element's condition, not just its mean.

    Two elements can share a weighted condition index and
    need opposite responses: one uniformly fair, the other
    mostly good with a severe pocket that is growing. The
    balance reports the severe tail, the good body, and
    the movement of the tail since the last inspection,
    because a cs4 share that doubled matters more than a
    cs4 share that is merely large and stable — the first
    is a mechanism still running, the second is damage
    already done and priced.
    """
    good = require_finite_range(cs1_share, "cs1_share", 0.0, 1.0)
    fair = require_finite_range(cs2_share, "cs2_share", 0.0, 1.0)
    poor = require_finite_range(cs3_share, "cs3_share", 0.0, 1.0)
    severe = require_finite_range(cs4_share, "cs4_share", 0.0, 1.0)
    previous = require_finite_range(previous_cs4_share, "previous_cs4_share", 0.0, 1.0)
    total = good + fair + poor + severe
    tail_growth = severe - previous
    weighted_index = 100.0 * (good + 0.75 * fair + 0.4 * poor)
    if abs(total - 1.0) > 0.02:
        verdict = "condition_shares_do_not_sum"
    elif tail_growth >= 0.05:
        verdict = "severe_tail_growing_fast"
    elif severe >= 0.15:
        verdict = "severe_tail_large_but_stable"
    elif poor + severe >= 0.3:
        verdict = "element_mostly_poor_or_worse"
    else:
        verdict = "condition_balance_sound"
    return state_result(
        verdict,
        shares_total=round(total, 4),
        weighted_condition_index=round(weighted_index, 2),
        severe_tail_share=severe,
        severe_tail_growth=round(tail_growth, 4),
        good_body_share=good,
    )
