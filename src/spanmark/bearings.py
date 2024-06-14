"""Bridge bearings: register, offset readings, replacement planning.

Bearings are life-limited components. Each register entry carries
its design life, so the replacement date is arithmetic, not memory;
offset readings show whether a bearing is still travelling or has
walked toward the edge of its plinth. Replacement costs are planning
figures per bearing type, stated in one table.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_horizon_years,
    require_int_range,
    require_positive,
    require_text,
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
        location=require_text(location, "location"),
        bearing_type=require_choice(bearing_type, "bearing_type", BEARING_TYPES),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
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
    return store.create_reading(
        "bearings",
        bearing_id,
        "bearing",
        "bearing_readings",
        values,
        actor,
        "bearing_reading",
        detail,
    )


def list_bearings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("bearings", bridge_id)


def transition_bearing(store: Store, *, actor: str, bearing_id: int, status: str) -> dict[str, Any]:
    """Retire a bearing as replaced or removed; it cannot return.

    A replaced bearing leaves the replacement programme and stops
    accepting offset readings; its successor is a new register
    entry with its own design life.
    """
    return transition_component(store, "bearings", bearing_id, actor, status, "bearing")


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
    return {
        "bearing_id": int(row["id"]),
        "bridge_id": int(row["bridge_id"]),
        "bridge_code": row["bridge_code"],
        "code": row["code"],
        "bearing_type": row["bearing_type"],
        "condition": int(row["condition"]),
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


def bearing_assessment(store: Store, bearing_id: int, *, as_of: str) -> dict[str, Any]:
    store.require_row("bearings", bearing_id)
    row = store.fetch_one(_LATEST_OFFSET_SQL, (bearing_id, bearing_id))
    if row is None:
        raise ValidationError("bearing is not in service")
    return _assess(row, as_of)


def replacement_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Bearings due within the horizon, costed by due year."""
    horizon_years = require_horizon_years(horizon_years)
    rows = store.fetch_all(_LATEST_OFFSET_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    horizon_days = horizon_years * 366
    due = [row for row in assessed if int(row["remaining_days"]) <= horizon_days]
    due.sort(key=lambda row: (str(row["replacement_due_on"]), str(row["bridge_code"])))
    total, by_year = planning.costed_by_year(due, "replacement_due_on", "replacement_cents")
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "bearings_due": len(due),
        "total_cents": total,
        "by_year_cents": by_year,
        "items": due,
    }
