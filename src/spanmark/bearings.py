"""Bridge bearings: register, offset readings, replacement planning.

Bearings are life-limited components. Each register entry carries
its design life, so the replacement date is arithmetic, not memory;
offset readings show whether a bearing is still travelling or has
walked toward the edge of its plinth. Replacement costs are planning
figures per bearing type, stated in one table.
"""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    parse_date,
    require_choice,
    require_code,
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
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "code": require_code(code),
        "location": require_text(location, "location"),
        "bearing_type": require_choice(bearing_type, "bearing_type", BEARING_TYPES),
        "installed_on": parse_date(installed_on, "installed_on").isoformat(),
        "design_life_years": require_int_range(design_life_years, "design_life_years", 5, 100),
        "vertical_capacity_kn": require_positive(
            vertical_capacity_kn, "vertical_capacity_kn", max_value=200_000.0
        ),
        "condition": require_int_range(condition, "condition", 0, 9),
        "status": "in_service",
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        try:
            return store.create_row(
                "bearings",
                values,
                actor=actor,
                entity="bearing",
                label="bearing",
                detail=str(values["code"]),
            )
        except sqlite3.IntegrityError:
            raise ConflictError(
                f"bearing code {values['code']} already exists on bridge {bridge_id}"
            ) from None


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
    if not math.isfinite(offset_mm) or abs(offset_mm) > 500:
        raise ValidationError("offset_mm must be between -500 and 500")
    if not math.isfinite(rotation_mrad) or abs(rotation_mrad) > 100:
        raise ValidationError("rotation_mrad must be between -100 and 100")
    values: dict[str, Any] = {
        "bearing_id": bearing_id,
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "offset_mm": float(offset_mm),
        "rotation_mrad": float(rotation_mrad),
        "measured_by": require_text(measured_by, "measured_by", max_length=120),
    }
    with store.transaction():
        bearing = store.require_row("bearings", bearing_id, "bearing")
        if bearing["status"] != "in_service":
            raise ValidationError(f"bearing is {bearing['status']}, not in service")
        return store.create_row(
            "bearing_readings",
            values,
            actor=actor,
            entity="bearing_reading",
            label="bearing reading",
            detail=f"offset {offset_mm:g} mm",
        )


def list_bearings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_all(
        "SELECT * FROM bearings WHERE bridge_id = ? ORDER BY code",
        (bridge_id,),
    )


def replacement_due_on(installed_on: str, design_life_years: int) -> str:
    installed = parse_date(installed_on, "installed_on")
    return add_months(installed, design_life_years * 12).isoformat()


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
    store.require_row("bearings", bearing_id, "bearing")
    row = store.fetch_one(_LATEST_OFFSET_SQL, (bearing_id, bearing_id))
    if row is None:
        raise ValidationError("bearing is not in service")
    return _assess(row, as_of)


def replacement_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Bearings due within the horizon, costed by due year."""
    if horizon_years < 0 or horizon_years > 50:
        raise ValidationError("horizon_years must be between 0 and 50")
    rows = store.fetch_all(_LATEST_OFFSET_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    horizon_days = horizon_years * 366
    due = [row for row in assessed if int(row["remaining_days"]) <= horizon_days]
    due.sort(key=lambda row: (str(row["replacement_due_on"]), str(row["bridge_code"])))
    by_year: dict[str, int] = {}
    for row in due:
        year = str(row["replacement_due_on"])[:4]
        by_year[year] = by_year.get(year, 0) + int(row["replacement_cents"])
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "bearings_due": len(due),
        "total_cents": sum(int(row["replacement_cents"]) for row in due),
        "by_year_cents": by_year,
        "items": due,
    }
