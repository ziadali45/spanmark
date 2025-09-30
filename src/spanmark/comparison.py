"""Side-by-side bridge comparison for investment discussions.

Health, risk, and value for the whole chosen set come from the
set-based queries in reports, risk, and economics; comparing ten
bridges costs the same handful of statements as comparing two.
"""

from __future__ import annotations

import json
from typing import Any

from spanmark import economics, reports, risk
from spanmark.errors import NotFoundError, ValidationError
from spanmark.store import Store
from spanmark.validation import require_count, state_result


def compare_bridges(store: Store, bridge_ids: list[int], *, as_of: str) -> dict[str, Any]:
    require_count(len(bridge_ids), "bridge_ids", max_count=1000, min_count=2)
    if len(set(bridge_ids)) != len(bridge_ids):
        raise ValidationError("bridge ids must be distinct")
    bridges = store.fetch_all(
        "SELECT id, code, name, status, year_built, length_m FROM bridges "
        "WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(bridge_ids),),
    )
    by_id = {int(row["id"]): row for row in bridges}
    missing = [bridge_id for bridge_id in bridge_ids if bridge_id not in by_id]
    if missing:
        raise NotFoundError(f"bridge {missing[0]} not found")
    health = {int(row["bridge_id"]): row for row in reports.health_rows(store, bridge_ids)}
    scored = {
        int(row["bridge_id"]): row
        for row in risk.risk_rows(store, as_of=as_of, bridge_ids=bridge_ids)
    }
    values = {int(row["bridge_id"]): row for row in economics.bridge_values(store, bridge_ids)}
    rows = [
        {
            "bridge_id": bridge_id,
            "code": by_id[bridge_id]["code"],
            "name": by_id[bridge_id]["name"],
            "status": by_id[bridge_id]["status"],
            "year_built": by_id[bridge_id]["year_built"],
            "length_m": by_id[bridge_id]["length_m"],
            "health_index": health[bridge_id]["health_index"],
            "risk_score": scored[bridge_id]["risk_score"],
            "risk_band": scored[bridge_id]["band"],
            "replacement_cents": values[bridge_id]["replacement_cents"],
            "depreciated_cents": values[bridge_id]["depreciated_cents"],
            "severity_1_open": health[bridge_id]["severity_1_open"],
            "severity_2_open": health[bridge_id]["severity_2_open"],
        }
        for bridge_id in bridge_ids
    ]
    return state_result(
        "bridges_compared",
        as_of=as_of,
        bridges=rows,
        worst_health_code=min(rows, key=lambda row: float(row["health_index"]))["code"],
        highest_risk_code=max(rows, key=lambda row: float(row["risk_score"]))["code"],
        total_replacement_cents=sum(int(row["replacement_cents"]) for row in rows),
    )
