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

import math
from typing import Any

from spanmark.registers import (
    RegisterSpec,
    attention_summary,
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    deviation_state,
    first_failure_state,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)
from spanmark.wind import scruton_number as _scruton_number

CABLE_PLANES = ("single_central", "double_edge", "double_inclined", "hanger")
# Measured tension may drift this far from design before the cable
# needs engineering attention; erection tolerances and temperature
# explain a few percent, not a tenth of the design load.
TENSION_TOLERANCE_PCT = 10.0
# Broken wires in one inspection that raise attention regardless
# of tension: wire breaks cluster, and each break sheds load onto
# its neighbours in the same strand bundle.
BROKEN_WIRE_ALERT = 3
_SPEC = RegisterSpec("stay_cables", "cable_readings", "stay cable", "stay_cable")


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
        anchor_location,
        installed_on,
        plane=require_choice(plane, "plane", CABLE_PLANES),
        strand_count=require_int_range(strand_count, "strand_count", 1, 500),
        design_tension_kn=require_positive(
            design_tension_kn, "design_tension_kn", max_value=100_000.0
        ),
        place_key="anchor_location",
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
    return record_reading(store, _SPEC, cable_id, values, actor, detail)


def list_cables(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("stay_cables", bridge_id)


def transition_cable(store: Store, *, actor: str, cable_id: int, status: str) -> dict[str, Any]:
    """Retire a stay cable as replaced or removed; no return.

    A replaced stay is registered fresh with its own design
    tension, because re-tensioning targets belong to the new
    cable, not to the distressed one it succeeds.
    """
    return transition_register(store, _SPEC, cable_id, actor, status)


def tension_deviation_pct(design_tension_kn: float, measured_tension_kn: float) -> float:
    """Signed percentage drift of measured tension from design.

    Positive means the stay has picked up load its neighbours shed;
    negative means it has relaxed or slipped at an anchorage. The
    sign matters because the two directions have different causes
    and different remedies, so it is never folded to an absolute.
    """
    return round(100.0 * (measured_tension_kn - design_tension_kn) / design_tension_kn, 2)


def _assess(cable: dict[str, Any], latest: dict[str, Any] | None) -> dict[str, Any]:
    design = float(cable["design_tension_kn"])
    result: dict[str, Any] = {
        "cable_id": int(cable["id"]),
        "bridge_id": int(cable["bridge_id"]),
        "code": cable["code"],
        "plane": cable["plane"],
        "anchor_location": cable["anchor_location"],
        "strand_count": int(cable["strand_count"]),
        "design_tension_kn": design,
        "condition": int(cable["condition"]),
    }
    if latest is None:
        result.update(
            {
                "state": "no_reading",
                "latest_tension_kn": None,
                "deviation_pct": None,
                "broken_wires": None,
                "measured_on": None,
            }
        )
        return result
    measured = float(latest["tension_kn"])
    deviation = tension_deviation_pct(design, measured)
    broken = int(latest["broken_wires"])
    state = deviation_state(
        deviation,
        tolerance_pct=TENSION_TOLERANCE_PCT,
        low_state="under_tensioned",
        high_state="over_tensioned",
        ok_state="within_tolerance",
    )
    if broken >= BROKEN_WIRE_ALERT:
        state = "wire_breaks"
    elif broken > 0 and state == "within_tolerance":
        state = "monitor"
    result.update(
        {
            "state": state,
            "latest_tension_kn": measured,
            "deviation_pct": deviation,
            "broken_wires": broken,
            "measured_on": latest["measured_on"],
        }
    )
    return result


def cable_assessment(store: Store, cable_id: int) -> dict[str, Any]:
    cable = store.require_row("stay_cables", cable_id)
    latest = store.fetch_one(
        "SELECT tension_kn, broken_wires, measured_on FROM cable_readings "
        "WHERE cable_id = ? ORDER BY measured_on DESC, id DESC LIMIT 1",
        (cable_id,),
    )
    return _assess(cable, latest)


def _assessed_cables(store: Store, bridge_id: int | None) -> list[dict[str, Any]]:
    """Every in-service cable assessed against its newest reading.

    One query joins cables to their latest reading; a null bridge
    filter means the whole network. A cable with no reading is
    assessed as unmeasured, never silently healthy.
    """
    rows = store.fetch_all(
        """
        SELECT c.*, r.tension_kn AS latest_tension_kn,
               r.broken_wires AS latest_broken_wires,
               r.measured_on AS latest_measured_on
        FROM stay_cables c
        LEFT JOIN cable_readings r ON r.id = (
            SELECT r2.id FROM cable_readings r2
            WHERE r2.cable_id = c.id
            ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
        )
        WHERE c.status = 'in_service' AND (? IS NULL OR c.bridge_id = ?)
        ORDER BY c.bridge_id, c.code
        """,
        (bridge_id, bridge_id),
    )
    assessed_rows: list[dict[str, Any]] = []
    for row in rows:
        latest = None
        if row["latest_tension_kn"] is not None:
            latest = {
                "tension_kn": row["latest_tension_kn"],
                "broken_wires": row["latest_broken_wires"],
                "measured_on": row["latest_measured_on"],
            }
        assessed_rows.append(_assess(row, latest))
    return assessed_rows


def cable_attention(store: Store) -> dict[str, Any]:
    """In-service stays outside tolerance or shedding wires."""
    assessed = _assessed_cables(store, None)
    items = [row for row in assessed if row["state"] != "within_tolerance"]
    return attention_summary("cables_checked", assessed, items)


def fan_summary(store: Store, bridge_id: int) -> dict[str, Any]:
    """Load picture of one bridge's whole stay fan.

    Totals compare design tension against the newest measured
    tension per in-service cable, split by plane, so a fan that is
    shedding load from one edge to the other shows up as opposite
    signed deviations rather than a reassuring net zero. Cables
    with no reading count as unmeasured and contribute design
    tension only; they never borrow a neighbour's measurement.
    """
    store.require_row("bridges", bridge_id)
    assessed_rows = _assessed_cables(store, bridge_id)
    planes: dict[str, dict[str, Any]] = {}
    states: dict[str, int] = {}
    worst: dict[str, Any] | None = None
    unmeasured = 0
    for assessed in assessed_rows:
        states[str(assessed["state"])] = states.get(str(assessed["state"]), 0) + 1
        plane = planes.setdefault(
            str(assessed["plane"]),
            {
                "plane": assessed["plane"],
                "cables": 0,
                "design_tension_kn": 0.0,
                "measured_tension_kn": 0.0,
                "measured_cables": 0,
            },
        )
        plane["cables"] += 1
        plane["design_tension_kn"] += float(assessed["design_tension_kn"])
        if assessed["latest_tension_kn"] is None:
            unmeasured += 1
        else:
            plane["measured_tension_kn"] += float(assessed["latest_tension_kn"])
            plane["measured_cables"] += 1
            deviation = abs(float(assessed["deviation_pct"]))
            if worst is None or deviation > abs(float(worst["deviation_pct"])):
                worst = assessed
    for plane in planes.values():
        plane["design_tension_kn"] = round(float(plane["design_tension_kn"]), 2)
        plane["measured_tension_kn"] = round(float(plane["measured_tension_kn"]), 2)
    return {
        "bridge_id": bridge_id,
        "cables_in_service": len(assessed_rows),
        "unmeasured_cables": unmeasured,
        "states": states,
        "planes": [planes[name] for name in sorted(planes)],
        "worst_deviation": worst,
    }


def fundamental_frequency_hz(
    *,
    tension_kn: float,
    length_m: float,
    mass_per_m_kg: float,
) -> float:
    """First vibration frequency of a taut stay cable.

    The taut-string relation is how cable tension is measured
    in the field without touching the anchorage: pluck or
    record the cable, read the frequency, and the tension
    follows from length and mass.
    """
    tension = require_positive(tension_kn, "tension_kn", max_value=100_000.0)
    length = require_positive(length_m, "length_m", max_value=2_000.0)
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=1_000.0)
    return round(math.sqrt(tension * 1000.0 / mass) / (2.0 * length), 4)


def tension_from_frequency_kn(
    *,
    frequency_hz: float,
    length_m: float,
    mass_per_m_kg: float,
) -> float:
    """Cable tension implied by a measured vibration frequency.

    The inverse of the taut-string relation, and the number
    that gets compared with design tension after a frequency
    survey of the fan.
    """
    frequency = require_positive(frequency_hz, "frequency_hz", max_value=100.0)
    length = require_positive(length_m, "length_m", max_value=2_000.0)
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=1_000.0)
    return round(mass * (2.0 * length * frequency) ** 2 / 1000.0, 2)


# Scruton number below which rain-wind vibration of a stay is
# expected without dampers or surface treatment.
CABLE_SCRUTON_ALERT = 10.0


def cable_scruton_number(
    *,
    mass_per_m_kg: float,
    log_decrement: float,
    diameter_m: float,
) -> float:
    """Mass-damping parameter for stay cable vibration.

    Light, smooth, lightly damped stays are the ones that
    dance in rain and wind; the Scruton number combines the
    three properties that decide it into one screening figure.
    """
    require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=1_000.0)
    require_finite_range(log_decrement, "log_decrement", 0.0, 1.0)
    require_positive(diameter_m, "diameter_m", max_value=2.0)
    return _scruton_number(mass_per_m_kg, log_decrement, diameter_m)


def vibration_assessment(
    *,
    mass_per_m_kg: float,
    log_decrement: float,
    diameter_m: float,
    has_damper: bool,
) -> dict[str, Any]:
    """Screen a stay for rain-wind vibration susceptibility."""
    scruton = cable_scruton_number(
        mass_per_m_kg=mass_per_m_kg, log_decrement=log_decrement, diameter_m=diameter_m
    )
    state = first_failure_state(
        (scruton < CABLE_SCRUTON_ALERT and has_damper, "damper_required_and_fitted"),
        (scruton < CABLE_SCRUTON_ALERT, "vibration_susceptible"),
    )
    return {
        "scruton_number": scruton,
        "has_damper": has_damper,
        "state": state,
    }
