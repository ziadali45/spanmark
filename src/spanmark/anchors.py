"""Ground anchors tying abutments and retaining walls to rock.

An anchor is a tendon whose far end is grouted into ground the
inspector will never see again. The only evidence it still holds
is a lift-off test at the head: load still there, displacement
still small, and no corrosion eating the strand where it passes
through the structure. Each anchor carries its design load and
the lock-off load it was left at, so a lift-off reading reads as
load retained or load lost, not as a bare number.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import (
    RegisterSpec,
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
    require_text,
)

ANCHOR_TYPES = ("strand", "bar", "removable_strand", "double_corrosion_protected")
# Load loss beyond this share of lock-off means the bonded length
# is creeping or the strand is slipping in its grout.
LOAD_LOSS_ALERT_PCT = 15.0
# Head displacement beyond this under lift-off suggests the free
# length is stretching more than elastic theory allows for it.
DISPLACEMENT_ALERT_MM = 25.0
# Section loss beyond this share at the head leaves too little
# strand to trust the design load on the next lift-off.
CORROSION_ALERT_PCT = 10.0
_SPEC = RegisterSpec("ground_anchors", "anchor_readings", "ground anchor", "ground_anchor")


def register_anchor(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    anchor_type: str,
    design_load_kn: float,
    lock_off_load_kn: float,
    free_length_m: float,
    bonded_length_m: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        anchor_type=require_choice(anchor_type, "anchor_type", ANCHOR_TYPES),
        design_load_kn=require_positive(design_load_kn, "design_load_kn", max_value=20_000.0),
        lock_off_load_kn=require_positive(lock_off_load_kn, "lock_off_load_kn", max_value=20_000.0),
        free_length_m=require_positive(free_length_m, "free_length_m", max_value=200.0),
        bonded_length_m=require_positive(bonded_length_m, "bonded_length_m", max_value=100.0),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "ground_anchors", values, actor, "ground_anchor", label="ground anchor"
    )


def record_lift_off(
    store: Store,
    *,
    actor: str,
    anchor_id: int,
    measured_on: str,
    lift_off_load_kn: float,
    head_displacement_mm: float,
    corrosion_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    load = require_finite_range(lift_off_load_kn, "lift_off_load_kn", 0.0, 20_000.0)
    values = reading_values(
        "anchor_id",
        anchor_id,
        measured_on,
        measured_by,
        lift_off_load_kn=load,
        head_displacement_mm=require_finite_range(
            head_displacement_mm, "head_displacement_mm", 0.0, 500.0
        ),
        corrosion_pct=require_finite_range(corrosion_pct, "corrosion_pct", 0.0, 100.0),
    )
    detail = f"ground anchor {anchor_id} lifted off at {load:g} kN"
    return record_reading(store, _SPEC, anchor_id, values, actor, detail)


def list_anchors(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("ground_anchors", bridge_id)


def transition_anchor(store: Store, *, actor: str, anchor_id: int, status: str) -> dict[str, Any]:
    """Retire an anchor as replaced or removed; no return.

    A de-stressed anchor's bonded length stays in the ground as
    dead steel; its successor is drilled and grouted fresh, with
    its own lock-off load and lift-off history.
    """
    return transition_register(store, _SPEC, anchor_id, actor, status)
