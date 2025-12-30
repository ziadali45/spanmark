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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    deviation_state,
    lookup_table_value,
    percent_change,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
    verdict_result,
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
_SPEC = registers.RegisterSpec("stay_cables", "cable_readings", "stay cable")


register_cable = registers.component_register(
    _SPEC,
    (
        ("plane", registers.choice_field(CABLE_PLANES)),
        ("strand_count", registers.int_field(1, 500)),
        ("design_tension_kn", registers.positive_field(100_000.0)),
    ),
    place_key="anchor_location",
    label="cable",
)

record_tension = registers.reading_recorder(
    _SPEC,
    "cable_id",
    (
        ("tension_kn", registers.positive_field(100_000.0)),
        ("broken_wires", registers.int_field(0, 10_000)),
    ),
    lambda cid, values: f"cable {cid} tension {values['tension_kn']:g} kN",
)


# A replaced stay is registered fresh with its own design
# tension; re-tensioning targets belong to the new cable.
list_cables, transition_cable = registers.list_and_transition(_SPEC, "cable_id")


def tension_deviation_pct(design_tension_kn: float, measured_tension_kn: float) -> float:
    """Signed percentage drift of measured tension from design.

    Positive means the stay has picked up load its neighbours shed;
    negative means it has relaxed or slipped at an anchorage. The
    sign matters because the two directions have different causes
    and different remedies, so it is never folded to an absolute.
    """
    return round(percent_change(measured_tension_kn, design_tension_kn), 2)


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
            state_result(
                "no_reading",
                latest_tension_kn=None,
                deviation_pct=None,
                broken_wires=None,
                measured_on=None,
            )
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
    result.update(
        verdict_result(
            (broken >= BROKEN_WIRE_ALERT, "wire_breaks"),
            (broken > 0 and state == "within_tolerance", "monitor"),
            ok_state=state,
            latest_tension_kn=measured,
            deviation_pct=deviation,
            broken_wires=broken,
            measured_on=latest["measured_on"],
        )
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
    return registers.attention_summary("cables_checked", assessed, items)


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
    return state_result(
        "cables_unmeasured_present" if unmeasured else "all_cables_measured",
        bridge_id=bridge_id,
        cables_in_service=len(assessed_rows),
        unmeasured_cables=unmeasured,
        states=states,
        planes=[planes[name] for name in sorted(planes)],
        worst_deviation=worst,
    )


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
    return verdict_result(
        (scruton < CABLE_SCRUTON_ALERT and has_damper, "damper_required_and_fitted"),
        (scruton < CABLE_SCRUTON_ALERT, "vibration_susceptible"),
        scruton_number=scruton,
        has_damper=has_damper,
    )


# Anchorage protection system and the corrosion rate it
# still allows at the socket, micrometres per year: the
# socket is where stay cables actually die.
SOCKET_PROTECTION_RATE = {
    "sealed_grease_cap": 2.0,
    "dehumidified": 1.0,
    "painted_only": 12.0,
    "unprotected": 30.0,
}
# Wire section loss share at which remaining wires carry
# enough extra stress to accelerate further breaks.
SECTION_LOSS_ALERT_SHARE = 0.05


def socket_corrosion_assessment(
    *,
    socket_protection: str,
    years_since_sealed: float,
    wire_diameter_mm: float,
    broken_wires: int,
    total_wires: int,
    tension_utilisation: float,
) -> dict[str, Any]:
    """Socket corrosion and broken wires against remaining section.

    Water sits in the socket, wires corrode where nobody can
    see, and each break loads its neighbours harder. Section
    loss from corrosion depth and broken wires together state
    how much of the cable is still really there, and tension
    utilisation states how much that matters today.
    """
    rate, known = lookup_table_value(SOCKET_PROTECTION_RATE, socket_protection, "unprotected")
    years = require_finite_range(years_since_sealed, "years_since_sealed", 0.0, 200.0)
    wire = require_positive(wire_diameter_mm, "wire_diameter_mm", max_value=50.0)
    broken = require_count(broken_wires, "broken_wires", max_count=100_000, min_count=0)
    total = require_count(total_wires, "total_wires", max_count=100_000)
    utilisation = require_finite_range(tension_utilisation, "tension_utilisation", 0.0, 2.0)
    corrosion_depth_mm = rate * years / 1000.0
    remaining_diameter = max(wire - 2.0 * corrosion_depth_mm, 0.0)
    corrosion_loss_share = 1.0 - (remaining_diameter / wire) ** 2
    broken_share = broken / total if total else 0.0
    section_loss_share = 1.0 - (1.0 - corrosion_loss_share) * (1.0 - broken_share)
    effective_utilisation = utilisation / max(1.0 - section_loss_share, 0.01)
    return verdict_result(
        (not known, "protection_unknown_unprotected_assumed"),
        (effective_utilisation >= 1.0, "remaining_section_overloaded"),
        (broken >= BROKEN_WIRE_ALERT, "wire_breaks_clustering"),
        (section_loss_share >= SECTION_LOSS_ALERT_SHARE, "section_loss_significant"),
        (socket_protection == "unprotected", "socket_unprotected"),
        ok_state="socket_protection_holding",
        socket_protection=socket_protection,
        corrosion_depth_mm=round(corrosion_depth_mm, 3),
        section_loss_share=round(section_loss_share, 4),
        effective_utilisation=round(effective_utilisation, 3),
        broken_wires=broken,
    )


# Frequency gain a cross-tie network gives a stay, by tie
# arrangement: a single tie to a neighbour couples two
# cables, a full net couples the fan, and a rigid spacer
# mostly moves the problem to its own connections.
CROSS_TIE_FREQUENCY_GAIN = {
    "single_tie": 1.15,
    "double_tie": 1.3,
    "full_net": 1.55,
    "rigid_spacer": 1.05,
}
# Tie spacing beyond this share of cable length leaves the
# longest free segment free to gallop on its own.
TIE_SPACING_SHARE_LIMIT = 0.4


def cross_tie_assessment(
    *,
    tie_arrangement: str,
    cable_length_m: float,
    tie_spacing_m: float,
    fundamental_frequency_hz: float,
    amplitude_mm: float,
    allowable_amplitude_mm: float,
    tie_force_capacity_kn: float,
    tie_force_demand_kn: float,
) -> dict[str, Any]:
    """Screen a cross-tie network against stay vibration.

    Ties raise the cable's effective frequency and split
    its free length, but only where they actually are: a
    net tied near the deck leaves the upper segment to
    gallop alone, and a tie asked for more force than
    its clamps hold becomes debris in the first storm.
    Amplitude after tying is estimated from the frequency
    gain, because response falls as the cable stiffens
    out of the wind's preferred band.
    """
    gain, known = lookup_table_value(CROSS_TIE_FREQUENCY_GAIN, tie_arrangement, "rigid_spacer")
    length = require_positive(cable_length_m, "cable_length_m", max_value=2_000.0)
    spacing = require_positive(tie_spacing_m, "tie_spacing_m", max_value=2_000.0)
    frequency = require_positive(
        fundamental_frequency_hz, "fundamental_frequency_hz", max_value=50.0
    )
    amplitude = require_finite_range(amplitude_mm, "amplitude_mm", 0.0, 5_000.0)
    allowable = require_positive(
        allowable_amplitude_mm, "allowable_amplitude_mm", max_value=5_000.0
    )
    capacity = require_positive(tie_force_capacity_kn, "tie_force_capacity_kn", max_value=100_000.0)
    demand = require_finite_range(tie_force_demand_kn, "tie_force_demand_kn", 0.0, 100_000.0)
    spacing_share = spacing / length
    tied_frequency = frequency * gain
    tied_amplitude = amplitude / gain**2
    return verdict_result(
        (not known, "tie_arrangement_unknown_rigid_assumed"),
        (demand > capacity, "tie_clamp_overloaded"),
        (spacing_share > TIE_SPACING_SHARE_LIMIT, "free_segment_too_long"),
        (tied_amplitude > allowable, "amplitude_still_excessive"),
        (tied_amplitude > 0.8 * allowable, "amplitude_margin_thin"),
        ok_state="cross_ties_effective",
        tie_arrangement=tie_arrangement,
        tied_frequency_hz=round(tied_frequency, 4),
        tied_amplitude_mm=round(tied_amplitude, 2),
        spacing_share=round(spacing_share, 4),
        tie_utilisation=round(demand / capacity, 4),
    )
