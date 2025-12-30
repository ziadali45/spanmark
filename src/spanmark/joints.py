"""Expansion joints and their measured gap readings.

A joint gap means little without the temperature at which it was
measured: the deck grows and shrinks with temperature, so readings
are corrected back to a 20 C reference gap using the bridge length
and a standard thermal coefficient. A reference gap near zero means
the joint is closing up (locked-joint risk in hot weather); a
reference gap near the movement capacity means it is opening beyond
its design range in cold weather.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.store import Store
from spanmark.thermal import EXPANSION_PER_C
from spanmark.validation import (
    lookup_table_value,
    parse_date,
    require_below,
    require_finite_range,
    require_percent,
    require_positive,
    state_result,
    verdict_result,
)

JOINT_TYPES = ("strip_seal", "modular", "finger", "sliding_plate", "asphaltic_plug", "open")
JOINT_STATUSES = ("in_service", "sealed", "replaced", "removed")
# Sealing is reversible maintenance, not retirement: a sealed joint
# can return to service or still be replaced; replaced and removed
# are terminal, as for every component register.
JOINT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "in_service": ("sealed", "replaced", "removed"),
    "sealed": ("in_service", "replaced", "removed"),
    "replaced": (),
    "removed": (),
}
REFERENCE_TEMPERATURE_C = 20.0
# Deck thermal coefficient, shared with the thermal module so
# joint gaps and deck expansion cannot disagree.
THERMAL_COEFFICIENT = EXPANSION_PER_C["steel"]
# Margin to either end of the movement range that raises attention.
MARGIN_ALERT_MM = 5.0
STALE_READING_DAYS = 366
_SPEC = registers.RegisterSpec(
    "expansion_joints", "joint_readings", "joint", "joint_reading", "create", "expansion_joint"
)


register_joint = registers.component_register(
    _SPEC,
    (
        ("joint_type", registers.choice_field(JOINT_TYPES)),
        ("movement_capacity_mm", registers.positive_field(2_000.0)),
    ),
    label="joint",
)

record_reading = registers.reading_recorder(
    _SPEC,
    "joint_id",
    (
        ("gap_mm", registers.finite_field(0.0, 2_000.0)),
        ("temperature_c", registers.finite_field(-40.0, 60.0)),
    ),
    lambda _jid, values: f"gap {values['gap_mm']:g} mm at {values['temperature_c']:g} C",
)


# A sealed joint stops accepting gap readings until it returns
# to service; replaced and removed joints are terminal.
list_joints, transition_joint = registers.list_and_transition(
    _SPEC, "joint_id", JOINT_STATUSES, JOINT_TRANSITIONS
)


def _growth_mm(length_m: float, temperature_change_c: float) -> float:
    """Deck length change over a temperature change, in mm."""
    return THERMAL_COEFFICIENT * length_m * 1_000.0 * temperature_change_c


def reference_gap_mm(gap_mm: float, temperature_c: float, bridge_length_m: float) -> float:
    """Gap corrected to the reference temperature.

    A hot deck has expanded into the joint, so the measured gap is
    smaller than the reference gap by the thermal growth since the
    reference temperature; a cold deck has contracted away from it.
    """
    return round(gap_mm + _growth_mm(bridge_length_m, temperature_c - REFERENCE_TEMPERATURE_C), 2)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    capacity = float(row["movement_capacity_mm"])
    result = registers.assessed_identity(row, "joint_id", "joint_type")
    result["movement_capacity_mm"] = capacity
    if row["measured_on"] is None:
        result.update(state_result("no_reading", reference_gap_mm=None))
        return result
    reference = reference_gap_mm(
        float(row["gap_mm"]), float(row["temperature_c"]), float(row["length_m"])
    )
    measured = parse_date(str(row["measured_on"]), "measured_on")
    age_days = (parse_date(as_of, "as_of") - measured).days
    result.update(
        verdict_result(
            (reference <= MARGIN_ALERT_MM, "closure_risk"),
            (reference >= capacity - MARGIN_ALERT_MM, "over_open"),
            (age_days > STALE_READING_DAYS, "stale_reading"),
            ok_state="moving",
            measured_on=row["measured_on"],
            gap_mm=float(row["gap_mm"]),
            temperature_c=float(row["temperature_c"]),
            reference_gap_mm=reference,
            closure_margin_mm=reference,
            opening_margin_mm=round(capacity - reference, 2),
            reading_age_days=age_days,
        )
    )
    return result


_LATEST_READING_SQL = registers.latest_reading_sql(
    _SPEC,
    "joint_id",
    ("gap_mm", "temperature_c"),
    bridge_columns=("length_m",),
    reading_date_alias="measured_on",
)


def joint_assessment(store: Store, joint_id: int, *, as_of: str) -> dict[str, Any]:
    row = registers.in_service_row(
        store, "expansion_joints", joint_id, _LATEST_READING_SQL, "joint"
    )
    return _assess(row, as_of)


def joints_needing_attention(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Every in-service joint whose latest reading is not 'moving'."""
    rows = store.fetch_all(_LATEST_READING_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    return [row for row in assessed if row["state"] != "moving"]


def gap_at_temperature_mm(
    reference_gap_mm_value: float, temperature_c: float, bridge_length_m: float
) -> float:
    """Gap expected at a temperature, from the reference gap.

    The inverse of the reading correction, used to preset a
    joint on installation day: set the gap the deck temperature
    that morning dictates, not the reference figure on the
    drawing.
    """
    reference = require_finite_range(reference_gap_mm_value, "reference_gap_mm", 0.0, 2_000.0)
    temperature = require_finite_range(temperature_c, "temperature_c", -60.0, 80.0)
    length = require_positive(bridge_length_m, "bridge_length_m", max_value=10_000.0)
    return round(reference - _growth_mm(length, temperature - REFERENCE_TEMPERATURE_C), 2)


def preset_assessment(
    *,
    movement_capacity_mm: float,
    bridge_length_m: float,
    installation_temperature_c: float,
    min_temperature_c: float,
    max_temperature_c: float,
) -> dict[str, Any]:
    """Preset gap so the joint survives both temperature extremes.

    The reference gap is centred in the movement range after
    allowing for the full thermal swing; if the swing alone
    exceeds capacity, no preset saves the joint and the
    assessment says so instead of splitting the difference.
    """
    capacity = require_positive(movement_capacity_mm, "movement_capacity_mm", max_value=2_000.0)
    length = require_positive(bridge_length_m, "bridge_length_m", max_value=10_000.0)
    low = require_finite_range(min_temperature_c, "min_temperature_c", -60.0, 60.0)
    high = require_finite_range(max_temperature_c, "max_temperature_c", -60.0, 80.0)
    swing_mm = _growth_mm(length, high - low)
    reference_gap = (capacity - swing_mm) / 2.0 + _growth_mm(length, high - REFERENCE_TEMPERATURE_C)
    preset = gap_at_temperature_mm(reference_gap, installation_temperature_c, length)
    return state_result(
        "capacity_exceeded" if swing_mm > capacity else "acceptable",
        thermal_swing_mm=round(swing_mm, 2),
        movement_capacity_mm=capacity,
        reference_gap_mm=round(reference_gap, 2),
        preset_gap_mm=preset,
        gap_at_max_temperature_mm=gap_at_temperature_mm(reference_gap, high, length),
        gap_at_min_temperature_mm=gap_at_temperature_mm(reference_gap, low, length),
    )


# Compression seal working range as a share of its nominal
# width: below the low end it loses contact and leaks, above
# the high end it extrudes and tears.
SEAL_MIN_COMPRESSION = 0.15
SEAL_MAX_COMPRESSION = 0.55


def seal_assessment(
    *,
    seal_width_mm: float,
    gap_at_max_temperature_mm_value: float,
    gap_at_min_temperature_mm_value: float,
) -> dict[str, Any]:
    """Screen a compression seal across the temperature swing.

    The seal must stay compressed at the widest gap (coldest
    day) without being crushed at the narrowest (hottest);
    both ends of the swing are checked, not the average.
    """
    width = require_positive(seal_width_mm, "seal_width_mm", max_value=500.0)
    widest = require_finite_range(
        gap_at_min_temperature_mm_value, "gap_at_min_temperature_mm", 0.0, 1_000.0
    )
    narrowest = require_finite_range(
        gap_at_max_temperature_mm_value, "gap_at_max_temperature_mm", 0.0, 1_000.0
    )
    require_below(
        narrowest,
        "gap_at_max_temperature_mm",
        widest,
        "gap_at_min_temperature_mm",
        allow_equal=True,
    )
    compression_widest = (width - widest) / width
    compression_narrowest = (width - narrowest) / width
    return verdict_result(
        (compression_widest < SEAL_MIN_COMPRESSION, "seal_loses_contact"),
        (compression_narrowest > SEAL_MAX_COMPRESSION, "seal_overcompressed"),
        compression_at_widest_pct=round(compression_widest * 100.0, 2),
        compression_at_narrowest_pct=round(compression_narrowest * 100.0, 2),
    )


# Finger joint tooth engagement limits as a share of tooth
# length: below the minimum the teeth disengage under braking,
# above the maximum they butt and spall at full closure.
TOOTH_ENGAGEMENT_MIN_SHARE = 0.35
TOOTH_ENGAGEMENT_MAX_SHARE = 0.92
# Vertical step between finger plates that starts hammering
# tyres and loosening fixings, millimetres.
FINGER_STEP_ALERT_MM = 6.0


def finger_joint_assessment(
    *,
    tooth_length_mm: float,
    engagement_mm: float,
    vertical_step_mm: float,
    debris_fill_pct: float,
    movement_demand_mm: float,
) -> dict[str, Any]:
    """Finger joint engagement, step, and debris against demand.

    Finger teeth must stay meshed through the whole movement
    range without butting at closure. Debris packed between
    teeth steals engagement exactly when the deck expands,
    and a vertical step turns every axle into a hammer blow
    on the fixings.
    """
    tooth = require_positive(tooth_length_mm, "tooth_length_mm", max_value=2_000.0)
    engagement = require_finite_range(engagement_mm, "engagement_mm", 0.0, 2_000.0)
    step = require_finite_range(vertical_step_mm, "vertical_step_mm", 0.0, 200.0)
    debris = require_percent(debris_fill_pct, "debris_fill_pct")
    demand = require_finite_range(movement_demand_mm, "movement_demand_mm", 0.0, 2_000.0)
    clear_engagement = engagement * (1.0 - debris / 100.0)
    engagement_share = clear_engagement / tooth
    remaining_travel = tooth - clear_engagement
    return verdict_result(
        (engagement_share < TOOTH_ENGAGEMENT_MIN_SHARE, "teeth_disengaging"),
        (engagement_share > TOOTH_ENGAGEMENT_MAX_SHARE, "teeth_butting_at_closure"),
        (demand > remaining_travel, "movement_demand_exceeds_travel"),
        (step > FINGER_STEP_ALERT_MM, "finger_step_hammering"),
        (debris >= 40.0, "debris_packed_between_teeth"),
        ok_state="finger_joint_sound",
        engagement_share=round(engagement_share, 3),
        clear_engagement_mm=round(clear_engagement, 2),
        remaining_travel_mm=round(remaining_travel, 2),
        vertical_step_mm=step,
    )


# Leakage share a joint seal passes at design movement,
# by seal condition: a sound strip seal is a roof, a torn
# one is a funnel aimed at the bearing shelf below.
SEAL_LEAKAGE_SHARE = {
    "sound": 0.02,
    "aged": 0.15,
    "split": 0.55,
    "missing": 1.0,
}
# Trough utilisation above which the drainage trough
# under the joint spills onto the pier cap in a storm.
TROUGH_UTILISATION_ALERT = 0.85


def joint_drainage_assessment(
    *,
    seal_condition: str,
    rainfall_mm_per_hour: float,
    deck_catchment_m2: float,
    trough_capacity_litres_s: float,
    downpipe_capacity_litres_s: float,
    debris_blockage_pct: float,
) -> dict[str, Any]:
    """Screen joint leakage against trough and downpipe.

    Rain that crosses a failed seal does not vanish: it
    lands in the trough, and a trough or downpipe too
    small for the storm spills chloride water over the
    bearing shelf the seal was protecting. Debris in
    the trough takes capacity before the rain arrives,
    so blockage is priced as lost section, not as a
    maintenance note.
    """
    leakage, known = lookup_table_value(SEAL_LEAKAGE_SHARE, seal_condition, "missing")
    rain = require_finite_range(rainfall_mm_per_hour, "rainfall_mm_per_hour", 0.0, 500.0)
    catchment = require_positive(deck_catchment_m2, "deck_catchment_m2", max_value=1_000_000.0)
    trough = require_positive(
        trough_capacity_litres_s, "trough_capacity_litres_s", max_value=100_000.0
    )
    downpipe = require_positive(
        downpipe_capacity_litres_s, "downpipe_capacity_litres_s", max_value=100_000.0
    )
    blockage = require_percent(debris_blockage_pct, "debris_blockage_pct")
    # Millimetres per hour over square metres is litres
    # per hour; divide by 3,600 for litres per second.
    inflow = rain * catchment * leakage / 3_600.0
    effective_trough = trough * (1.0 - blockage / 100.0)
    governing = min(effective_trough, downpipe)
    utilisation = inflow / governing if governing else 0.0
    return verdict_result(
        (not known, "seal_condition_unknown_missing_assumed"),
        (utilisation > 1.0, "joint_drainage_overwhelmed"),
        (seal_condition in ("split", "missing"), "seal_failed_replace_before_winter"),
        (utilisation > TROUGH_UTILISATION_ALERT, "trough_margin_low"),
        (blockage >= 50.0, "trough_half_blocked_clean_now"),
        ok_state="joint_drainage_adequate",
        seal_condition=seal_condition,
        leakage_inflow_litres_s=round(inflow, 3),
        effective_trough_litres_s=round(effective_trough, 3),
        utilisation=round(utilisation, 4),
    )
