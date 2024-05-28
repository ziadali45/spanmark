"""Deck drainage: gullies, scuppers, and carrier pipes.

Standing water on a deck is a safety and durability problem: it
hides surface defects, feeds corrosion at joints, and aquaplanes
traffic. Each asset records the catchment it drains and its
hydraulic capacity, so the design-storm check is arithmetic — the
rational method, Q = C * i * A — reduced by the latest measured
blockage.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_code,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
)

DRAINAGE_KINDS = ("gully", "scupper", "carrier_pipe", "channel", "outfall")
# Design storm intensity for the capacity check, mm per hour. A
# 1-in-10-year short-duration storm for temperate lowland roads.
DESIGN_STORM_MM_H = 50.0
BLOCKAGE_ALERT_PCT = 40.0


def register_drainage(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    kind: str,
    location: str,
    catchment_m2: float,
    runoff_coefficient: float,
    capacity_l_s: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "code": require_code(code),
        "kind": require_choice(kind, "kind", DRAINAGE_KINDS),
        "location": require_text(location, "location"),
        "catchment_m2": require_positive(catchment_m2, "catchment_m2"),
        "runoff_coefficient": require_finite_range(
            runoff_coefficient, "runoff_coefficient", 0.05, 1.0
        ),
        "capacity_l_s": require_positive(capacity_l_s, "capacity_l_s"),
        "installed_on": parse_date(installed_on, "installed_on").isoformat(),
        "condition": require_int_range(condition, "condition", 0, 9),
        "status": "in_service",
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        conflict = f"drainage code {values['code']} already exists on bridge {bridge_id}"
        return store.create_unique(
            "drainage_assets", values, actor, "drainage_asset", conflict=conflict
        )


def record_blockage(
    store: Store,
    *,
    actor: str,
    drainage_id: int,
    measured_on: str,
    blockage_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "drainage_id": drainage_id,
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "blockage_pct": require_finite_range(blockage_pct, "blockage_pct", 0.0, 100.0),
        "measured_by": require_text(measured_by, "measured_by"),
    }
    with store.transaction():
        asset = store.require_row("drainage_assets", drainage_id)
        if asset["status"] != "in_service":
            raise ValidationError("blockage readings need an in-service drainage asset")
        detail = f"drainage {drainage_id} blockage {values['blockage_pct']}%"
        return store.create_row(
            "drainage_readings", values, actor, "drainage_asset", detail, "reading"
        )


def list_drainage(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.rows("drainage_assets", "code", "bridge_id = ?", (bridge_id,))


def design_flow_l_s(catchment_m2: float, runoff_coefficient: float) -> float:
    """Rational-method peak flow for the design storm, litres/second.

    Q = C * i * A with i in mm/h and A in m2 gives litres per hour
    directly (1 mm over 1 m2 is 1 litre); divide by 3600 for l/s.
    """
    return round(runoff_coefficient * DESIGN_STORM_MM_H * catchment_m2 / 3600.0, 3)


def _assess(asset: dict[str, Any], blockage_pct: float | None) -> dict[str, Any]:
    design = design_flow_l_s(float(asset["catchment_m2"]), float(asset["runoff_coefficient"]))
    blockage = blockage_pct or 0.0
    effective = round(float(asset["capacity_l_s"]) * (1.0 - blockage / 100.0), 3)
    if blockage >= BLOCKAGE_ALERT_PCT:
        state = "blocked"
    elif effective < design:
        state = "undersized"
    elif effective < design * 1.25:
        state = "marginal"
    else:
        state = "adequate"
    return {
        "drainage_id": asset["id"],
        "bridge_id": asset["bridge_id"],
        "code": asset["code"],
        "kind": asset["kind"],
        "state": state,
        "design_flow_l_s": design,
        "capacity_l_s": asset["capacity_l_s"],
        "blockage_pct": blockage_pct,
        "effective_capacity_l_s": effective,
        "headroom_l_s": round(effective - design, 3),
    }


def drainage_assessment(store: Store, drainage_id: int) -> dict[str, Any]:
    asset = store.require_row("drainage_assets", drainage_id)
    latest = store.fetch_one(
        "SELECT blockage_pct FROM drainage_readings WHERE drainage_id = ? "
        "ORDER BY measured_on DESC, id DESC LIMIT 1",
        (drainage_id,),
    )
    pct = float(latest["blockage_pct"]) if latest is not None else None
    return _assess(asset, pct)


def drainage_attention(store: Store) -> dict[str, Any]:
    """Assets that cannot pass the design storm as they stand.

    One query fetches every in-service asset with its latest
    blockage reading; the capacity arithmetic runs over those rows.
    """
    rows = store.fetch_all(
        """
        SELECT d.*, (
            SELECT r.blockage_pct FROM drainage_readings r
            WHERE r.drainage_id = d.id
            ORDER BY r.measured_on DESC, r.id DESC LIMIT 1
        ) AS latest_pct
        FROM drainage_assets d
        WHERE d.status = 'in_service'
        ORDER BY d.bridge_id, d.code
        """
    )
    assessed = []
    for row in rows:
        latest = row.pop("latest_pct")
        assessed.append(_assess(row, float(latest) if latest is not None else None))
    attention = [row for row in assessed if row["state"] in ("blocked", "undersized")]
    attention.sort(key=lambda row: (float(row["headroom_l_s"]), int(row["drainage_id"])))
    return {
        "assets_checked": len(assessed),
        "needing_attention": len(attention),
        "items": attention,
    }
