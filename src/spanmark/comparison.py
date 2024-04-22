"""Side-by-side bridge comparison for investment discussions."""

from __future__ import annotations

from typing import Any

from spanmark import economics, reports, risk
from spanmark.errors import ValidationError
from spanmark.store import Store


def compare_bridges(store: Store, bridge_ids: list[int], *, as_of: str) -> dict[str, Any]:
    if len(bridge_ids) < 2:
        raise ValidationError("compare at least two bridges")
    if len(set(bridge_ids)) != len(bridge_ids):
        raise ValidationError("bridge ids must be distinct")
    rows: list[dict[str, Any]] = []
    for bridge_id in bridge_ids:
        bridge = store.require_row("bridges", bridge_id, "bridge")
        health = reports.bridge_health(store, bridge_id)
        scored = risk.bridge_risk(store, bridge_id, as_of=as_of)
        value = economics.replacement_value(store, bridge_id)
        rows.append(
            {
                "bridge_id": bridge_id,
                "code": bridge["code"],
                "name": bridge["name"],
                "status": bridge["status"],
                "year_built": bridge["year_built"],
                "length_m": bridge["length_m"],
                "health_index": health["health_index"],
                "risk_score": scored["risk_score"],
                "risk_band": scored["band"],
                "replacement_cents": value["replacement_cents"],
                "depreciated_cents": value["depreciated_cents"],
                "severity_1_open": health["severity_1_open"],
                "severity_2_open": health["severity_2_open"],
            }
        )
    return {
        "as_of": as_of,
        "bridges": rows,
        "worst_health_code": min(rows, key=lambda row: float(row["health_index"]))["code"],
        "highest_risk_code": max(rows, key=lambda row: float(row["risk_score"]))["code"],
        "total_replacement_cents": sum(int(row["replacement_cents"]) for row in rows),
    }
