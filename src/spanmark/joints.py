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

from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    component_values,
    in_service_row,
    reading_values,
    transition_register,
)
from spanmark.registers import record_reading as _store_reading
from spanmark.store import Store
from spanmark.thermal import EXPANSION_PER_C
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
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
_SPEC = RegisterSpec(
    "expansion_joints", "joint_readings", "joint", "joint_reading", "create", "expansion_joint"
)


def register_joint(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    joint_type: str,
    movement_capacity_mm: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        joint_type=require_choice(joint_type, "joint_type", JOINT_TYPES),
        movement_capacity_mm=require_positive(
            movement_capacity_mm, "movement_capacity_mm", max_value=2_000.0
        ),
    )
    return store.create_on_bridge(
        "expansion_joints", values, actor, "expansion_joint", label="joint"
    )


def record_reading(
    store: Store,
    *,
    actor: str,
    joint_id: int,
    measured_on: str,
    gap_mm: float,
    temperature_c: float,
    measured_by: str,
) -> dict[str, Any]:
    gap_mm = require_finite_range(gap_mm, "gap_mm", 0, 2_000)
    temperature_c = require_finite_range(temperature_c, "temperature_c", -40, 60)
    values = reading_values(
        "joint_id",
        joint_id,
        measured_on,
        measured_by,
        gap_mm=float(gap_mm),
        temperature_c=float(temperature_c),
    )
    detail = f"gap {gap_mm:g} mm at {temperature_c:g} C"
    return _store_reading(store, _SPEC, joint_id, values, actor, detail)


def list_joints(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("expansion_joints", bridge_id)


def transition_joint(store: Store, *, actor: str, joint_id: int, status: str) -> dict[str, Any]:
    """Seal, unseal, replace, or remove a joint under its table.

    A sealed joint stops accepting gap readings until it returns
    to service; replaced and removed joints are terminal.
    """
    return transition_register(
        store, _SPEC, joint_id, actor, status, JOINT_STATUSES, JOINT_TRANSITIONS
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
    result = assessed_identity(row, "joint_id", "joint_type")
    result["movement_capacity_mm"] = capacity
    if row["measured_on"] is None:
        result.update({"state": "no_reading", "reference_gap_mm": None})
        return result
    reference = reference_gap_mm(
        float(row["gap_mm"]), float(row["temperature_c"]), float(row["length_m"])
    )
    measured = parse_date(str(row["measured_on"]), "measured_on")
    age_days = (parse_date(as_of, "as_of") - measured).days
    if reference <= MARGIN_ALERT_MM:
        state = "closure_risk"
    elif reference >= capacity - MARGIN_ALERT_MM:
        state = "over_open"
    elif age_days > STALE_READING_DAYS:
        state = "stale_reading"
    else:
        state = "moving"
    result.update(
        {
            "state": state,
            "measured_on": row["measured_on"],
            "gap_mm": float(row["gap_mm"]),
            "temperature_c": float(row["temperature_c"]),
            "reference_gap_mm": reference,
            "closure_margin_mm": reference,
            "opening_margin_mm": round(capacity - reference, 2),
            "reading_age_days": age_days,
        }
    )
    return result


_LATEST_READING_SQL = """
SELECT j.*, b.code AS bridge_code, b.length_m AS length_m,
       r.measured_on AS measured_on, r.gap_mm AS gap_mm,
       r.temperature_c AS temperature_c
FROM expansion_joints j
JOIN bridges b ON b.id = j.bridge_id
LEFT JOIN joint_readings r ON r.id = (
    SELECT r2.id FROM joint_readings r2
    WHERE r2.joint_id = j.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE j.status = 'in_service' AND (? IS NULL OR j.id = ?)
ORDER BY b.code, j.code
"""


def joint_assessment(store: Store, joint_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(store, "expansion_joints", joint_id, _LATEST_READING_SQL, "joint")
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
    return {
        "thermal_swing_mm": round(swing_mm, 2),
        "movement_capacity_mm": capacity,
        "reference_gap_mm": round(reference_gap, 2),
        "preset_gap_mm": preset,
        "gap_at_max_temperature_mm": gap_at_temperature_mm(reference_gap, high, length),
        "gap_at_min_temperature_mm": gap_at_temperature_mm(reference_gap, low, length),
        "state": "capacity_exceeded" if swing_mm > capacity else "acceptable",
    }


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
    if narrowest > widest:
        raise ValidationError("gap at max temperature must not exceed gap at min")
    compression_widest = (width - widest) / width
    compression_narrowest = (width - narrowest) / width
    if compression_widest < SEAL_MIN_COMPRESSION:
        state = "seal_loses_contact"
    elif compression_narrowest > SEAL_MAX_COMPRESSION:
        state = "seal_overcompressed"
    else:
        state = "acceptable"
    return {
        "compression_at_widest_pct": round(compression_widest * 100.0, 2),
        "compression_at_narrowest_pct": round(compression_narrowest * 100.0, 2),
        "state": state,
    }
