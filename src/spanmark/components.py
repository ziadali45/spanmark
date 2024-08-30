"""Cross-register component view across every component register.

Each component register assesses its own state; this module answers
the questions that span registers — which bridges carry component
risk right now, and what the combined renewal cashflow looks like
when bearing replacements and recoats fall in the same years.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    anchors,
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    dehumidification,
    drainage,
    fatigue,
    fenders,
    joints,
    lighting,
    seismic,
    sensors,
    settlement,
    surfacing,
    tendons,
)
from spanmark.store import Store

# States that need action before the next routine cycle, per register.
_URGENT = {"closure_risk", "over_open", "offset_alert", "breakdown_alert", "overdue"}
_CABLE_URGENT = {"wire_breaks", "over_tensioned", "under_tensioned"}


def _bearing_states(store: Store, as_of: str) -> list[dict[str, Any]]:
    programme = bearings.replacement_programme(store, as_of=as_of, horizon_years=50)
    return list(programme["items"])


def _coating_states(store: Store, as_of: str) -> list[dict[str, Any]]:
    programme = coatings.recoat_programme(store, as_of=as_of, horizon_years=50)
    return list(programme["items"])


def component_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Urgent component states across registers, grouped by bridge."""
    joint_rows = joints.joints_needing_attention(store, as_of=as_of)
    bearing_rows = [row for row in _bearing_states(store, as_of) if row["state"] in _URGENT]
    coating_rows = [row for row in _coating_states(store, as_of) if row["state"] in _URGENT]
    cable_rows = [
        row for row in cables.cable_attention(store)["items"] if row["state"] in _CABLE_URGENT
    ]
    drainage_rows = list(drainage.drainage_attention(store)["items"])
    barrier_rows = list(barriers.barrier_attention(store)["items"])
    fatigue_rows = list(fatigue.fatigue_attention(store, as_of=as_of)["items"])
    cathodic_rows = list(cathodic.cathodic_attention(store, as_of=as_of)["items"])
    seismic_rows = list(seismic.seismic_attention(store)["items"])
    tendon_rows = list(tendons.tendon_attention(store)["items"])
    settlement_rows = list(settlement.settlement_attention(store)["items"])
    surfacing_rows = list(surfacing.surfacing_attention(store, as_of=as_of)["items"])
    fender_rows = list(fenders.fender_attention(store)["items"])
    anchor_rows = list(anchors.anchor_attention(store)["items"])
    sensor_rows = list(sensors.sensor_attention(store, as_of=as_of)["items"])
    lighting_rows = list(lighting.lighting_attention(store, as_of=as_of)["items"])
    dehumidification_rows = list(
        dehumidification.dehumidification_attention(store, as_of=as_of)["items"]
    )
    # Register name, its urgent rows, and the count key the answer
    # has always used for it; bearings/coatings/cables keep their
    # older "_urgent" naming so existing readers do not break.
    grouped = (
        ("joints", joint_rows, "joints_needing_attention"),
        ("bearings", bearing_rows, "bearings_urgent"),
        ("coatings", coating_rows, "coatings_urgent"),
        ("cables", cable_rows, "cables_urgent"),
        ("drainage", drainage_rows, "drainage_needing_attention"),
        ("barriers", barrier_rows, "barriers_needing_attention"),
        ("fatigue", fatigue_rows, "fatigue_needing_attention"),
        ("cathodic", cathodic_rows, "cathodic_needing_attention"),
        ("seismic", seismic_rows, "seismic_needing_attention"),
        ("tendons", tendon_rows, "tendons_needing_attention"),
        ("settlement", settlement_rows, "settlement_needing_attention"),
        ("surfacing", surfacing_rows, "surfacing_needing_attention"),
        ("fenders", fender_rows, "fenders_needing_attention"),
        ("anchors", anchor_rows, "anchors_needing_attention"),
        ("sensors", sensor_rows, "sensors_needing_attention"),
        ("lighting", lighting_rows, "lighting_needing_attention"),
        ("dehumidification", dehumidification_rows, "dehumidification_needing_attention"),
    )
    by_bridge: dict[int, dict[str, Any]] = {}
    for register, rows, _count_key in grouped:
        for row in rows:
            bridge_id = int(row["bridge_id"])
            if bridge_id not in by_bridge:
                entry: dict[str, Any] = {"bridge_id": bridge_id, "total": 0}
                entry.update({name: 0 for name, _rows, _key in grouped})
                by_bridge[bridge_id] = entry
            by_bridge[bridge_id][register] += 1
            by_bridge[bridge_id]["total"] += 1
    bridges = sorted(by_bridge.values(), key=lambda e: (-int(e["total"]), int(e["bridge_id"])))
    answer: dict[str, Any] = {"as_of": as_of}
    answer.update({count_key: len(rows) for _name, rows, count_key in grouped})
    answer.update({"bridges_affected": len(bridges), "bridges": bridges})
    return answer


def renewal_cashflow(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Combined bearing and recoat spend by year over the horizon."""
    bearing = bearings.replacement_programme(store, as_of=as_of, horizon_years=horizon_years)
    coating = coatings.recoat_programme(store, as_of=as_of, horizon_years=horizon_years)
    years = sorted(set(bearing["by_year_cents"]) | set(coating["by_year_cents"]))
    by_year = {
        year: {
            "bearings_cents": int(bearing["by_year_cents"].get(year, 0)),
            "coatings_cents": int(coating["by_year_cents"].get(year, 0)),
            "total_cents": int(bearing["by_year_cents"].get(year, 0))
            + int(coating["by_year_cents"].get(year, 0)),
        }
        for year in years
    }
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "bearings_due": bearing["bearings_due"],
        "zones_due": coating["zones_due"],
        "total_cents": int(bearing["total_cents"]) + int(coating["total_cents"]),
        "by_year": by_year,
    }
