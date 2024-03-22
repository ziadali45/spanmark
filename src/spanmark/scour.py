"""Scour monitoring at piers: depth readings and trend alerts.

Scour depth is measured below the reference bed level. A pier whose
latest reading crosses the alert depth, or is deepening fast between
readings, is flagged for the underwater inspection programme.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_choice, require_text

SCOUR_METHODS = ("diver", "sonar", "rod", "survey")
ALERT_DEPTH_M = 2.0
RAPID_DEEPENING_M_PER_YEAR = 0.5


def record_reading(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    pier_ref: str,
    measured_on: str,
    depth_m: float,
    method: str,
) -> dict[str, Any]:
    if depth_m < 0 or depth_m > 50:
        raise ValidationError("depth_m must be between 0 and 50")
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "pier_ref": require_text(pier_ref, "pier_ref", max_length=40),
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "depth_m": depth_m,
        "method": require_choice(method, "method", SCOUR_METHODS),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        reading_id = store.insert("scour_readings", values)
        store.audit(actor, "measure", "scour_reading", reading_id, f"{depth_m} m")
        return store.require_row("scour_readings", reading_id, "scour reading")


def pier_trend(store: Store, bridge_id: int, pier_ref: str) -> dict[str, Any]:
    store.require_row("bridges", bridge_id, "bridge")
    rows = store.fetch_all(
        "SELECT * FROM scour_readings WHERE bridge_id = ? AND pier_ref = ? "
        "ORDER BY measured_on, id",
        (bridge_id, pier_ref),
    )
    if not rows:
        return {"bridge_id": bridge_id, "pier_ref": pier_ref, "readings": 0}
    latest = rows[-1]
    result: dict[str, Any] = {
        "bridge_id": bridge_id,
        "pier_ref": pier_ref,
        "readings": len(rows),
        "latest_depth_m": latest["depth_m"],
        "latest_on": latest["measured_on"],
        "alert": float(latest["depth_m"]) >= ALERT_DEPTH_M,
    }
    if len(rows) >= 2:
        first = rows[0]
        years = (
            parse_date(str(latest["measured_on"]), "measured_on")
            - parse_date(str(first["measured_on"]), "measured_on")
        ).days / 365.25
        if years > 0:
            rate = (float(latest["depth_m"]) - float(first["depth_m"])) / years
            result["deepening_m_per_year"] = round(rate, 3)
            result["rapid"] = rate >= RAPID_DEEPENING_M_PER_YEAR
    return result


def scour_alerts(store: Store) -> list[dict[str, Any]]:
    """Piers whose latest reading is at or beyond the alert depth."""
    return store.fetch_all(
        """
        SELECT r.bridge_id, b.code AS bridge_code, r.pier_ref,
               r.depth_m, r.measured_on
        FROM scour_readings r JOIN bridges b ON b.id = r.bridge_id
        WHERE r.depth_m >= ?
          AND r.id = (
              SELECT r2.id FROM scour_readings r2
              WHERE r2.bridge_id = r.bridge_id AND r2.pier_ref = r.pier_ref
              ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
          )
        ORDER BY r.depth_m DESC, b.code
        """,
        (ALERT_DEPTH_M,),
    )


def list_readings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_all(
        "SELECT * FROM scour_readings WHERE bridge_id = ? ORDER BY pier_ref, measured_on, id",
        (bridge_id,),
    )
