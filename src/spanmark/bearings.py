"""Bridge bearings: register, offset readings, replacement planning.

Bearings are life-limited components. Each register entry carries
its design life, so the replacement date is arithmetic, not memory;
offset readings show whether a bearing is still travelling or has
walked toward the edge of its plinth. Replacement costs are planning
figures per bearing type, stated in one table.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    component_values,
    in_service_row,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.thermal import expansion_mm as thermal_expansion_mm
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    utilisation_state,
)

BEARING_TYPES = ("elastomeric", "pot", "spherical", "roller", "rocker", "sliding", "fixed")
# Planning replacement cost per bearing, cents, including jacking.
REPLACEMENT_CENTS: dict[str, int] = {
    "elastomeric": 1_800_000,
    "pot": 3_400_000,
    "spherical": 3_900_000,
    "roller": 2_600_000,
    "rocker": 2_200_000,
    "sliding": 2_900_000,
    "fixed": 1_500_000,
}
# Offset from the plinth centre that raises attention, millimetres.
OFFSET_ALERT_MM = 25.0
DUE_SOON_DAYS = 730
_SPEC = RegisterSpec(
    "bearings", "bearing_readings", "bearing", "bearing_reading", "create", "bearing"
)


def register_bearing(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    bearing_type: str,
    installed_on: str,
    design_life_years: int,
    vertical_capacity_kn: float,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        bearing_type=require_choice(bearing_type, "bearing_type", BEARING_TYPES),
        design_life_years=require_int_range(design_life_years, "design_life_years", 5, 100),
        vertical_capacity_kn=require_positive(
            vertical_capacity_kn, "vertical_capacity_kn", max_value=200_000.0
        ),
    )
    return store.create_on_bridge("bearings", values, actor, "bearing", label="bearing")


def record_offset(
    store: Store,
    *,
    actor: str,
    bearing_id: int,
    measured_on: str,
    offset_mm: float,
    rotation_mrad: float,
    measured_by: str,
) -> dict[str, Any]:
    offset_mm = require_finite_range(offset_mm, "offset_mm", -500, 500)
    rotation_mrad = require_finite_range(rotation_mrad, "rotation_mrad", -100, 100)
    values = reading_values(
        "bearing_id",
        bearing_id,
        measured_on,
        measured_by,
        offset_mm=float(offset_mm),
        rotation_mrad=float(rotation_mrad),
    )
    detail = f"offset {offset_mm:g} mm"
    return record_reading(store, _SPEC, bearing_id, values, actor, detail)


def list_bearings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("bearings", bridge_id)


def transition_bearing(store: Store, *, actor: str, bearing_id: int, status: str) -> dict[str, Any]:
    """Retire a bearing as replaced or removed; it cannot return.

    A replaced bearing leaves the replacement programme and stops
    accepting offset readings; its successor is a new register
    entry with its own design life.
    """
    return transition_register(store, _SPEC, bearing_id, actor, status)


def replacement_due_on(installed_on: str, design_life_years: int) -> str:
    return life_due_on(installed_on, "installed_on", design_life_years)


_LATEST_OFFSET_SQL = """
SELECT be.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.offset_mm AS offset_mm,
       r.rotation_mrad AS rotation_mrad
FROM bearings be
JOIN bridges b ON b.id = be.bridge_id
LEFT JOIN bearing_readings r ON r.id = (
    SELECT r2.id FROM bearing_readings r2
    WHERE r2.bearing_id = be.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE be.status = 'in_service' AND (? IS NULL OR be.id = ?)
ORDER BY b.code, be.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    due = replacement_due_on(str(row["installed_on"]), int(row["design_life_years"]))
    remaining = (parse_date(due, "due_on") - parse_date(as_of, "as_of")).days
    offset = float(row["offset_mm"]) if row["offset_mm"] is not None else None
    if remaining < 0:
        state = "overdue"
    elif offset is not None and abs(offset) >= OFFSET_ALERT_MM:
        state = "offset_alert"
    elif remaining <= DUE_SOON_DAYS:
        state = "due_soon"
    else:
        state = "in_life"
    assessed = assessed_identity(row, "bearing_id", "bearing_type")
    assessed.update(
        {
            "installed_on": row["installed_on"],
            "replacement_due_on": due,
            "remaining_days": remaining,
            "state": state,
            "latest_offset_mm": offset,
            "latest_rotation_mrad": (
                float(row["rotation_mrad"]) if row["rotation_mrad"] is not None else None
            ),
            "replacement_cents": REPLACEMENT_CENTS[str(row["bearing_type"])],
        }
    )
    return assessed


def bearing_assessment(store: Store, bearing_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(store, "bearings", bearing_id, _LATEST_OFFSET_SQL, "bearing")
    return _assess(row, as_of)


def replacement_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Bearings due within the horizon, costed by due year."""
    rows = store.fetch_all(_LATEST_OFFSET_SQL, (None, None))
    return planning.due_programme(
        [_assess(row, as_of) for row in rows],
        as_of=as_of,
        horizon_years=horizon_years,
        remaining_key="remaining_days",
        due_key="replacement_due_on",
        cents_key="replacement_cents",
        summary_key="bearings_due",
    )


# Share of movement capacity that must remain unused at the
# design temperature extremes for installation tolerance and
# the temperature nobody forecast.
MOVEMENT_RESERVE_SHARE = 0.2


def movement_demand_mm(
    *,
    expansion_length_m: float,
    material: str,
    temperature_range_c: float,
    shrinkage_microstrain: float = 0.0,
) -> float:
    """Travel a bearing must accommodate over the design range.

    Thermal movement over the expansion length plus concrete
    shrinkage shortening, which only ever moves one way and is
    the part most often forgotten at the fixed end.
    """
    length = require_positive(expansion_length_m, "expansion_length_m", max_value=2_000.0)
    thermal = thermal_expansion_mm(material, length, temperature_range_c)
    shrinkage = require_finite_range(shrinkage_microstrain, "shrinkage_microstrain", 0.0, 1_000.0)
    return round(thermal + shrinkage * 1e-6 * length * 1000.0, 2)


def movement_assessment(
    *,
    expansion_length_m: float,
    material: str,
    temperature_range_c: float,
    movement_capacity_mm: float,
    shrinkage_microstrain: float = 0.0,
) -> dict[str, Any]:
    """Screen bearing travel capacity against movement demand."""
    capacity = require_positive(movement_capacity_mm, "movement_capacity_mm", max_value=2_000.0)
    demand = movement_demand_mm(
        expansion_length_m=expansion_length_m,
        material=material,
        temperature_range_c=temperature_range_c,
        shrinkage_microstrain=shrinkage_microstrain,
    )
    usable = capacity * (1.0 - MOVEMENT_RESERVE_SHARE)
    state = utilisation_state(
        demand / capacity,
        over_state="capacity_exceeded",
        low_margin_state="reserve_consumed",
        alert=1.0 - MOVEMENT_RESERVE_SHARE,
    )
    return {
        "movement_demand_mm": demand,
        "movement_capacity_mm": capacity,
        "usable_capacity_mm": round(usable, 2),
        "utilisation": round(demand / capacity, 4),
        "state": state,
    }


# Jacks are rated with this margin over the load they lift,
# because a jack at its limit has no reserve for the load
# redistributing as its neighbour takes up.
JACK_MARGIN = 1.25


def jacking_assessment(
    *,
    bearing_reaction_kn: float,
    jack_count: int,
    jack_capacity_kn: float,
    lift_mm: float,
    plinth_gap_mm: float,
) -> dict[str, Any]:
    """Screen a bearing replacement lift: jacks and clearance.

    The deck must rise enough to free the old bearing and slide
    the new one in, on jacks that share the reaction with
    margin. Either failing stops the possession, so both are
    judged together before the closure is booked.
    """
    reaction = require_positive(bearing_reaction_kn, "bearing_reaction_kn", max_value=100_000.0)
    if jack_count < 1 or jack_count > 32:
        raise ValidationError("jack_count must be between 1 and 32")
    capacity = require_positive(jack_capacity_kn, "jack_capacity_kn", max_value=100_000.0)
    lift = require_positive(lift_mm, "lift_mm", max_value=500.0)
    gap = require_finite_range(plinth_gap_mm, "plinth_gap_mm", 0.0, 500.0)
    per_jack = reaction / jack_count
    required_capacity = per_jack * JACK_MARGIN
    if capacity < required_capacity:
        state = "jacks_undersized"
    elif lift <= gap:
        state = "insufficient_lift"
    else:
        state = "acceptable"
    return {
        "load_per_jack_kn": round(per_jack, 2),
        "required_jack_capacity_kn": round(required_capacity, 2),
        "lift_mm": lift,
        "plinth_gap_mm": gap,
        "clearance_mm": round(lift - gap, 2),
        "state": state,
    }


# Elastomeric bearing shear strain limit: movement over total
# rubber thickness. Beyond it the rubber tears at the shims
# instead of shearing, and the bearing walks.
SHEAR_STRAIN_LIMIT = 0.7


def elastomeric_assessment(
    *,
    movement_mm: float,
    rubber_thickness_mm: float,
    vertical_load_kn: float,
    plan_area_mm2: float,
) -> dict[str, Any]:
    """Screen an elastomeric bearing for shear strain and pressure.

    The bearing accommodates movement by shearing its rubber;
    strain is movement over thickness, and compressive stress
    is load over plan area. Either beyond its limit shortens
    bearing life from decades to years.
    """
    movement = require_finite_range(movement_mm, "movement_mm", 0.0, 2_000.0)
    thickness = require_positive(rubber_thickness_mm, "rubber_thickness_mm", max_value=1_000.0)
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=1e7)
    area = require_positive(plan_area_mm2, "plan_area_mm2", max_value=1e8)
    strain = movement / thickness
    stress_mpa = load * 1000.0 / area
    if strain > SHEAR_STRAIN_LIMIT:
        state = "shear_strain_exceeded"
    elif stress_mpa > 15.0:
        state = "compressive_stress_high"
    else:
        state = "acceptable"
    return {
        "shear_strain": round(strain, 4),
        "compressive_stress_mpa": round(stress_mpa, 3),
        "state": state,
    }


def pot_bearing_rotation_assessment(
    *,
    rotation_rad: float,
    rotation_capacity_rad: float,
    vertical_load_kn: float,
    pot_diameter_mm: float,
) -> dict[str, Any]:
    """Screen a pot bearing's rotation and contact pressure.

    Rotation capacity is the pot bearing's whole purpose;
    exceed it and the seal extrudes, the disc binds, and the
    bearing becomes a fixed point the pier never asked for.
    """
    rotation = require_finite_range(rotation_rad, "rotation_rad", 0.0, 0.1)
    capacity = require_positive(rotation_capacity_rad, "rotation_capacity_rad", max_value=0.1)
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=200_000.0)
    diameter = require_positive(pot_diameter_mm, "pot_diameter_mm", max_value=3_000.0)
    pressure_mpa = load * 1000.0 / (math.pi * diameter**2 / 4.0)
    state = utilisation_state(rotation / capacity, over_state="rotation_capacity_exceeded")
    return {
        "rotation_rad": rotation,
        "rotation_capacity_rad": capacity,
        "contact_pressure_mpa": round(pressure_mpa, 2),
        "state": state,
    }
