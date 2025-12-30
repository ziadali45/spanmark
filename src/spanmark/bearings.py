"""Bridge bearings: register, offset readings, replacement planning.

Bearings are life-limited components. Each register entry carries
its design life, so the replacement date is arithmetic, not memory;
offset readings show whether a bearing is still travelling or has
walked toward the edge of its plinth. Replacement costs are planning
figures per bearing type, stated in one table.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.thermal import expansion_mm as thermal_expansion_mm
from spanmark.validation import (
    circle_area,
    life_due_on,
    lookup_table_value,
    parse_date,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
    verdict_result,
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
_SPEC = registers.RegisterSpec(
    "bearings", "bearing_readings", "bearing", "bearing_reading", "create", "bearing"
)


register_bearing = registers.component_register(
    _SPEC,
    (
        ("bearing_type", registers.choice_field(BEARING_TYPES)),
        ("design_life_years", registers.int_field(5, 100)),
        ("vertical_capacity_kn", registers.positive_field(200_000.0)),
    ),
)

record_offset = registers.reading_recorder(
    _SPEC,
    "bearing_id",
    (
        ("offset_mm", registers.finite_field(-500.0, 500.0)),
        ("rotation_mrad", registers.finite_field(-100.0, 100.0)),
    ),
    lambda _bid, values: f"offset {values['offset_mm']:g} mm",
)


# A replaced bearing leaves the replacement programme; its
# successor is a new register entry with its own design life.
list_bearings, transition_bearing = registers.list_and_transition(_SPEC, "bearing_id")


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
    return registers.identity_result(
        row,
        "bearing_id",
        "bearing_type",
        verdict_result(
            (remaining < 0, "overdue"),
            (offset is not None and abs(offset) >= OFFSET_ALERT_MM, "offset_alert"),
            (remaining <= DUE_SOON_DAYS, "due_soon"),
            ok_state="in_life",
            installed_on=row["installed_on"],
            replacement_due_on=due,
            remaining_days=remaining,
            latest_offset_mm=offset,
            latest_rotation_mrad=(
                float(row["rotation_mrad"]) if row["rotation_mrad"] is not None else None
            ),
            replacement_cents=REPLACEMENT_CENTS[str(row["bearing_type"])],
        ),
    )


bearing_assessment, replacement_programme = registers.due_views(
    _SPEC,
    _LATEST_OFFSET_SQL,
    _assess,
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
    return state_result(
        state,
        movement_demand_mm=demand,
        movement_capacity_mm=capacity,
        usable_capacity_mm=round(usable, 2),
        utilisation=round(demand / capacity, 4),
    )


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
    jacks = require_count(jack_count, "jack_count", max_count=32)
    capacity = require_positive(jack_capacity_kn, "jack_capacity_kn", max_value=100_000.0)
    lift = require_positive(lift_mm, "lift_mm", max_value=500.0)
    gap = require_finite_range(plinth_gap_mm, "plinth_gap_mm", 0.0, 500.0)
    per_jack = reaction / jacks
    required_capacity = per_jack * JACK_MARGIN
    return verdict_result(
        (capacity < required_capacity, "jacks_undersized"),
        (lift <= gap, "insufficient_lift"),
        load_per_jack_kn=round(per_jack, 2),
        required_jack_capacity_kn=round(required_capacity, 2),
        lift_mm=lift,
        plinth_gap_mm=gap,
        clearance_mm=round(lift - gap, 2),
    )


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
    return verdict_result(
        (strain > SHEAR_STRAIN_LIMIT, "shear_strain_exceeded"),
        (stress_mpa > 15.0, "compressive_stress_high"),
        shear_strain=round(strain, 4),
        compressive_stress_mpa=round(stress_mpa, 3),
    )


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
    pressure_mpa = load * 1000.0 / circle_area(diameter)
    state = utilisation_state(rotation / capacity, over_state="rotation_capacity_exceeded")
    return state_result(
        state,
        rotation_rad=rotation,
        rotation_capacity_rad=capacity,
        contact_pressure_mpa=round(pressure_mpa, 2),
    )


# Sliding friction coefficient by bearing surface pair, dry:
# PTFE on stainless is the design assumption, steel on steel
# is what a seized sliding bearing becomes.
FRICTION_COEFFICIENT = {
    "ptfe_stainless": 0.03,
    "ptfe_mild_steel": 0.06,
    "bronze_steel": 0.12,
    "steel_steel": 0.30,
    "elastomer_concrete": 0.40,
}
# Horizontal restraint above this share of vertical load
# starts designing the pier for a load it never carried.
RESTRAINT_SHARE_ALERT = 0.10


def bearing_friction_assessment(
    *,
    surface_pair: str,
    vertical_load_kn: float,
    pier_horizontal_capacity_kn: float,
    movement_demand_mm: float,
    movement_capacity_mm: float,
) -> dict[str, Any]:
    """Horizontal restraint a sliding bearing passes to its pier.

    A sliding bearing is a promise that thermal movement
    costs almost no horizontal force. Friction breaks that
    promise in proportion to vertical load, and a surface
    pair worse than PTFE on stainless is the usual reason a
    pier cracks at the bearing shelf. Movement demand past
    capacity turns friction into impact.
    """
    coefficient, known = lookup_table_value(FRICTION_COEFFICIENT, surface_pair, "steel_steel")
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=200_000.0)
    pier_capacity = require_positive(
        pier_horizontal_capacity_kn, "pier_horizontal_capacity_kn", max_value=200_000.0
    )
    demand = require_finite_range(movement_demand_mm, "movement_demand_mm", 0.0, 2_000.0)
    capacity = require_positive(movement_capacity_mm, "movement_capacity_mm", max_value=2_000.0)
    restraint_kn = coefficient * load
    restraint_share = restraint_kn / load
    pier_utilisation = restraint_kn / pier_capacity
    return verdict_result(
        (not known, "surface_pair_unknown_steel_assumed"),
        (demand > capacity, "movement_capacity_exceeded"),
        (pier_utilisation > 1.0, "pier_horizontal_overload"),
        (restraint_share > RESTRAINT_SHARE_ALERT, "friction_restraint_high"),
        ok_state="bearing_slides_freely",
        surface_pair=surface_pair,
        friction_coefficient=coefficient,
        restraint_kn=round(restraint_kn, 2),
        pier_utilisation=round(pier_utilisation, 3),
        movement_margin_mm=round(capacity - demand, 2),
    )


# Hold-down capacity retained after corrosion and fatigue,
# by restraint detail: a cast-in anchor keeps most of its
# grip, a bolted keeper plate loses it at the bolt holes
# first, and a loose keeper is a stop, not a restraint.
HOLD_DOWN_RETENTION = {
    "cast_in_anchor": 0.9,
    "bolted_keeper": 0.75,
    "welded_keeper": 0.85,
    "loose_keeper": 0.4,
}
# Uplift demand above this share of retained capacity
# leaves no room for the gust that has not been measured.
UPLIFT_UTILISATION_ALERT = 0.8


def bearing_uplift_assessment(
    *,
    restraint_detail: str,
    dead_load_kn: float,
    wind_uplift_kn: float,
    traffic_uplift_kn: float,
    hold_down_capacity_kn: float,
    gap_mm: float,
) -> dict[str, Any]:
    """Screen a bearing against net uplift and keeper duty.

    Bearings are seated by dead load; wind suction and
    eccentric traffic try to lift the girder off its
    plinth, and the keeper detail is all that answers
    once dead load is beaten. The gap already open at
    the bearing says whether uplift is a calculation or
    a measurement, and retained capacity after corrosion
    decides whether the keeper is a restraint or a
    witness. A loose keeper is reported as its own
    state because tightening it is cheaper than any
    strengthening that follows.
    """
    retention, known = lookup_table_value(HOLD_DOWN_RETENTION, restraint_detail, "loose_keeper")
    dead = require_positive(dead_load_kn, "dead_load_kn", max_value=200_000.0)
    wind = require_finite_range(wind_uplift_kn, "wind_uplift_kn", 0.0, 200_000.0)
    traffic = require_finite_range(traffic_uplift_kn, "traffic_uplift_kn", 0.0, 200_000.0)
    capacity = require_positive(hold_down_capacity_kn, "hold_down_capacity_kn", max_value=200_000.0)
    gap = require_finite_range(gap_mm, "gap_mm", 0.0, 500.0)
    net_uplift = max(0.0, wind + traffic - dead)
    retained = capacity * retention
    utilisation = net_uplift / retained if retained else 0.0
    return verdict_result(
        (not known, "restraint_detail_unknown_loose_assumed"),
        (gap > 0.0 and net_uplift > 0.0, "bearing_lifting_gap_open"),
        (utilisation > 1.0, "hold_down_overloaded"),
        (restraint_detail == "loose_keeper" and net_uplift > 0.0, "loose_keeper_on_uplift_duty"),
        (utilisation > UPLIFT_UTILISATION_ALERT, "uplift_margin_low"),
        (gap > 0.0, "gap_open_without_uplift_check_seating"),
        ok_state="bearing_seated",
        restraint_detail=restraint_detail,
        net_uplift_kn=round(net_uplift, 2),
        retained_capacity_kn=round(retained, 2),
        utilisation=round(utilisation, 4),
        seating_margin_kn=round(dead - wind - traffic, 2),
    )
