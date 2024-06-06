"""Stay cables: register, tension readings, wire-break attention.

On a cable-stayed or suspended span the stays are the structure.
Each cable carries a design tension from the erection stage;
measured tension drifting away from design means load has
redistributed, and broken wires found at inspection mean the
remaining strands carry more than their share. Both signals are
tracked per cable so a single distressed stay is never averaged
away across the whole fan.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_int_range,
    require_positive,
    require_text,
)

CABLE_PLANES = ("single_central", "double_edge", "double_inclined", "hanger")
# Measured tension may drift this far from design before the cable
# needs engineering attention; erection tolerances and temperature
# explain a few percent, not a tenth of the design load.
TENSION_TOLERANCE_PCT = 10.0
# Broken wires in one inspection that raise attention regardless
# of tension: wire breaks cluster, and each break sheds load onto
# its neighbours in the same strand bundle.
BROKEN_WIRE_ALERT = 3


def register_cable(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    plane: str,
    anchor_location: str,
    strand_count: int,
    design_tension_kn: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        plane=require_choice(plane, "plane", CABLE_PLANES),
        anchor_location=require_text(anchor_location, "anchor_location"),
        strand_count=require_int_range(strand_count, "strand_count", 1, 500),
        design_tension_kn=require_positive(
            design_tension_kn, "design_tension_kn", max_value=100_000.0
        ),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge("stay_cables", values, actor, "stay_cable", label="cable")


def record_tension(
    store: Store,
    *,
    actor: str,
    cable_id: int,
    measured_on: str,
    tension_kn: float,
    broken_wires: int,
    measured_by: str,
) -> dict[str, Any]:
    values = reading_values(
        "cable_id",
        cable_id,
        measured_on,
        measured_by,
        tension_kn=require_positive(tension_kn, "tension_kn", max_value=100_000.0),
        broken_wires=require_int_range(broken_wires, "broken_wires", 0, 10_000),
    )
    detail = f"cable {cable_id} tension {values['tension_kn']:g} kN"
    return store.create_reading(
        "stay_cables",
        cable_id,
        "stay cable",
        "cable_readings",
        values,
        actor,
        "stay_cable",
        detail,
        "reading",
    )


def list_cables(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("stay_cables", bridge_id)


def transition_cable(store: Store, *, actor: str, cable_id: int, status: str) -> dict[str, Any]:
    """Retire a stay cable as replaced or removed; no return.

    A replaced stay is registered fresh with its own design
    tension, because re-tensioning targets belong to the new
    cable, not to the distressed one it succeeds.
    """
    return transition_component(store, "stay_cables", cable_id, actor, status, "stay_cable")
