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

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    assessed_attention,
    assessed_identity,
    component_values,
    create_component,
    in_service_row,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import require_choice, require_finite_range, require_positive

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
        location,
        installed_on,
        anchor_type=require_choice(anchor_type, "anchor_type", ANCHOR_TYPES),
        design_load_kn=require_positive(design_load_kn, "design_load_kn", max_value=20_000.0),
        lock_off_load_kn=require_positive(lock_off_load_kn, "lock_off_load_kn", max_value=20_000.0),
        free_length_m=require_positive(free_length_m, "free_length_m", max_value=200.0),
        bonded_length_m=require_positive(bonded_length_m, "bonded_length_m", max_value=100.0),
    )
    return create_component(store, _SPEC, values, actor)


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


_LATEST_LIFT_OFF_SQL = latest_reading_sql(
    _SPEC, "anchor_id", ("lift_off_load_kn", "head_displacement_mm", "corrosion_pct")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    design = float(row["design_load_kn"])
    lock_off = float(row["lock_off_load_kn"])
    lift_off = row["lift_off_load_kn"]
    if lift_off is None:
        state = "no_reading"
        load_loss_pct = None
        design_utilisation = None
        displacement = None
        corrosion = None
    else:
        load = float(lift_off)
        load_loss_pct = 100.0 * (lock_off - load) / lock_off if lock_off > 0 else 0.0
        design_utilisation = load / design if design > 0 else 0.0
        displacement = float(row["head_displacement_mm"])
        corrosion = float(row["corrosion_pct"])
        if load > design:
            state = "over_design_load"
        elif load_loss_pct > LOAD_LOSS_ALERT_PCT:
            state = "load_loss_alert"
        elif corrosion > CORROSION_ALERT_PCT:
            state = "corrosion_alert"
        elif displacement > DISPLACEMENT_ALERT_MM:
            state = "displacement_alert"
        else:
            state = "sound"
    assessed = assessed_identity(row, "anchor_id", "anchor_type")
    assessed.update(
        {
            "location": row["location"],
            "design_load_kn": design,
            "lock_off_load_kn": lock_off,
            "free_length_m": float(row["free_length_m"]),
            "bonded_length_m": float(row["bonded_length_m"]),
            "lift_off_load_kn": float(lift_off) if lift_off is not None else None,
            "load_loss_pct": round(load_loss_pct, 2) if load_loss_pct is not None else None,
            "design_utilisation": (
                round(design_utilisation, 3) if design_utilisation is not None else None
            ),
            "head_displacement_mm": displacement,
            "corrosion_pct": corrosion,
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def anchor_assessment(store: Store, anchor_id: int) -> dict[str, Any]:
    row = in_service_row(store, "ground_anchors", anchor_id, _LATEST_LIFT_OFF_SQL, "ground anchor")
    return _assess(row)


def anchor_attention(store: Store) -> dict[str, Any]:
    """Anchors losing load or section, largest load loss first."""
    return assessed_attention(
        store.fetch_all(_LATEST_LIFT_OFF_SQL, (None, None)),
        assess=_assess,
        checked_key="anchors_checked",
        healthy_states=("sound", "no_reading"),
        sort_key=lambda row: (-float(row["load_loss_pct"] or 0.0), int(row["anchor_id"])),
    )


# Ultimate grout-ground bond stress by ground class, kPa, for
# screening bonded length; proof testing remains the evidence.
BOND_STRESS_KPA = {"rock": 800.0, "dense_sand": 250.0, "clay": 120.0, "weathered_rock": 400.0}
# Factor on ultimate bond for a working anchor load.
BOND_FACTOR = 2.0


def bond_capacity_kn(
    *,
    borehole_diameter_m: float,
    bonded_length_m: float,
    ground_class: str,
) -> float:
    """Working pull-out capacity of the grouted bonded length.

    Capacity is bond stress over the borehole wall area,
    factored down to a working load. Doubling bonded length
    doubles capacity on paper; in weak ground the far end of
    a long bond carries little, which is why proof loads, not
    this arithmetic, accept an anchor.
    """
    diameter = require_positive(borehole_diameter_m, "borehole_diameter_m", max_value=1.0)
    length = require_positive(bonded_length_m, "bonded_length_m", max_value=60.0)
    if ground_class not in BOND_STRESS_KPA:
        raise ValidationError(f"ground_class must be one of: {', '.join(BOND_STRESS_KPA)}")
    ultimate = BOND_STRESS_KPA[ground_class] * math.pi * diameter * length
    return round(ultimate / BOND_FACTOR, 2)


def required_bonded_length_m(
    *,
    working_load_kn: float,
    borehole_diameter_m: float,
    ground_class: str,
) -> float:
    """Bonded length a working load needs in the stated ground."""
    load = require_positive(working_load_kn, "working_load_kn", max_value=100_000.0)
    diameter = require_positive(borehole_diameter_m, "borehole_diameter_m", max_value=1.0)
    if ground_class not in BOND_STRESS_KPA:
        raise ValidationError(f"ground_class must be one of: {', '.join(BOND_STRESS_KPA)}")
    per_metre = BOND_STRESS_KPA[ground_class] * math.pi * diameter / BOND_FACTOR
    return round(load / per_metre, 2)
