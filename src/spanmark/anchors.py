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
    assessed_identity,
    attention_summary,
    component_values,
    in_service_row,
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


_LATEST_LIFT_OFF_SQL = """
SELECT a.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.lift_off_load_kn AS lift_off_load_kn,
       r.head_displacement_mm AS head_displacement_mm,
       r.corrosion_pct AS corrosion_pct
FROM ground_anchors a
JOIN bridges b ON b.id = a.bridge_id
LEFT JOIN anchor_readings r ON r.id = (
    SELECT r2.id FROM anchor_readings r2
    WHERE r2.anchor_id = a.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE a.status = 'in_service' AND (? IS NULL OR a.id = ?)
ORDER BY b.code, a.code
"""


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
    rows = store.fetch_all(_LATEST_LIFT_OFF_SQL, (None, None))
    assessed = [_assess(row) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("sound", "no_reading")]
    urgent.sort(key=lambda row: (-float(row["load_loss_pct"] or 0.0), int(row["anchor_id"])))
    return attention_summary("anchors_checked", assessed, urgent)
