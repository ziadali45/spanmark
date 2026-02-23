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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    cylindrical_area_m2,
    percent_change,
    require_choice,
    require_positive,
    verdict_result,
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
_SPEC = registers.RegisterSpec("ground_anchors", "anchor_readings", "ground anchor")


register_anchor = registers.component_register(
    _SPEC,
    (
        ("anchor_type", registers.choice_field(ANCHOR_TYPES)),
        ("design_load_kn", registers.positive_field(20_000.0)),
        ("lock_off_load_kn", registers.positive_field(20_000.0)),
        ("free_length_m", registers.positive_field(200.0)),
        ("bonded_length_m", registers.positive_field(100.0)),
    ),
)

record_lift_off = registers.reading_recorder(
    _SPEC,
    "anchor_id",
    (
        ("lift_off_load_kn", registers.finite_field(0.0, 20_000.0)),
        ("head_displacement_mm", registers.finite_field(0.0, 500.0)),
        ("corrosion_pct", registers.percent_field()),
    ),
    lambda aid, values: f"ground anchor {aid} lifted off at {values['lift_off_load_kn']:g} kN",
)


# A de-stressed anchor's bonded length stays in the ground as
# dead steel; its successor is drilled and grouted fresh.
list_anchors, transition_anchor = registers.list_and_transition(_SPEC, "anchor_id")


_LATEST_LIFT_OFF_SQL = registers.latest_reading_sql(
    _SPEC, "anchor_id", ("lift_off_load_kn", "head_displacement_mm", "corrosion_pct")
)


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    design = float(row["design_load_kn"])
    lock_off = float(row["lock_off_load_kn"])
    lift_off = row["lift_off_load_kn"]
    if lift_off is None:
        load = 0.0
        load_loss_pct = None
        design_utilisation = None
        displacement = None
        corrosion = None
    else:
        load = float(lift_off)
        load_loss_pct = -percent_change(load, lock_off) if lock_off > 0 else 0.0
        design_utilisation = load / design if design > 0 else 0.0
        displacement = float(row["head_displacement_mm"])
        corrosion = float(row["corrosion_pct"])
    return registers.identity_result(
        row,
        "anchor_id",
        "anchor_type",
        verdict_result(
            (lift_off is None, "no_reading"),
            (load > design, "over_design_load"),
            (
                load_loss_pct is not None and load_loss_pct > LOAD_LOSS_ALERT_PCT,
                "load_loss_alert",
            ),
            (corrosion is not None and corrosion > CORROSION_ALERT_PCT, "corrosion_alert"),
            (
                displacement is not None and displacement > DISPLACEMENT_ALERT_MM,
                "displacement_alert",
            ),
            ok_state="sound",
            location=row["location"],
            design_load_kn=design,
            lock_off_load_kn=lock_off,
            free_length_m=float(row["free_length_m"]),
            bonded_length_m=float(row["bonded_length_m"]),
            lift_off_load_kn=float(lift_off) if lift_off is not None else None,
            load_loss_pct=round(load_loss_pct, 2) if load_loss_pct is not None else None,
            design_utilisation=(
                round(design_utilisation, 3) if design_utilisation is not None else None
            ),
            head_displacement_mm=displacement,
            corrosion_pct=corrosion,
            reading_on=row["reading_on"],
        ),
    )


def anchor_assessment(store: Store, anchor_id: int) -> dict[str, Any]:
    row = registers.in_service_row(
        store, "ground_anchors", anchor_id, _LATEST_LIFT_OFF_SQL, "ground anchor"
    )
    return _assess(row)


def anchor_attention(store: Store) -> dict[str, Any]:
    """Anchors losing load or section, largest load loss first."""
    return registers.attention_by_severity(
        store,
        _LATEST_LIFT_OFF_SQL,
        _assess,
        checked_key="anchors_checked",
        healthy_states=("sound", "no_reading"),
        severity_key="load_loss_pct",
        id_key="anchor_id",
    )


# Ultimate grout-ground bond stress by ground class, kPa, for
# screening bonded length; proof testing remains the evidence.
BOND_STRESS_KPA = {"rock": 800.0, "dense_sand": 250.0, "clay": 120.0, "weathered_rock": 400.0}
# Factor on ultimate bond for a working anchor load.
BOND_FACTOR = 2.0


def _bond_stress_kpa(ground_class: str) -> float:
    require_choice(ground_class, "ground_class", BOND_STRESS_KPA)
    return BOND_STRESS_KPA[ground_class]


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
    ultimate = _bond_stress_kpa(ground_class) * cylindrical_area_m2(
        diameter_m=diameter, length_m=length
    )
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
    per_metre = (
        _bond_stress_kpa(ground_class)
        * cylindrical_area_m2(diameter_m=diameter, length_m=1.0)
        / BOND_FACTOR
    )
    return round(load / per_metre, 2)
