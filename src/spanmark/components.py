"""Cross-register component view across every component register.

Each component register assesses its own state; this module answers
the questions that span registers — which bridges carry component
risk right now, and what the combined renewal cashflow looks like
when bearing replacements and recoats fall in the same years.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    drainage,
    fatigue,
    joints,
    seismic,
    settlement,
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
    grouped = (
        ("joints", joint_rows),
        ("bearings", bearing_rows),
        ("coatings", coating_rows),
        ("cables", cable_rows),
        ("drainage", drainage_rows),
        ("barriers", barrier_rows),
        ("fatigue", fatigue_rows),
        ("cathodic", cathodic_rows),
        ("seismic", seismic_rows),
        ("tendons", tendon_rows),
        ("settlement", settlement_rows),
    )
    by_bridge: dict[int, dict[str, Any]] = {}
    for register, rows in grouped:
        for row in rows:
            bridge_id = int(row["bridge_id"])
            if bridge_id not in by_bridge:
                entry: dict[str, Any] = {"bridge_id": bridge_id, "total": 0}
                entry.update({name: 0 for name, _rows in grouped})
                by_bridge[bridge_id] = entry
            by_bridge[bridge_id][register] += 1
            by_bridge[bridge_id]["total"] += 1
    bridges = sorted(by_bridge.values(), key=lambda e: (-int(e["total"]), int(e["bridge_id"])))
    return {
        "as_of": as_of,
        "joints_needing_attention": len(joint_rows),
        "bearings_urgent": len(bearing_rows),
        "coatings_urgent": len(coating_rows),
        "cables_urgent": len(cable_rows),
        "drainage_needing_attention": len(drainage_rows),
        "barriers_needing_attention": len(barrier_rows),
        "fatigue_needing_attention": len(fatigue_rows),
        "cathodic_needing_attention": len(cathodic_rows),
        "seismic_needing_attention": len(seismic_rows),
        "tendons_needing_attention": len(tendon_rows),
        "settlement_needing_attention": len(settlement_rows),
        "bridges_affected": len(bridges),
        "bridges": bridges,
    }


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
