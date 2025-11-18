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
from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    state_result,
)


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


def peer_benchmark_gap(
    *,
    health_index: float,
    peer_median_health: float,
    risk_score: float,
    peer_median_risk: float,
    peer_count: int,
) -> dict[str, Any]:
    """One bridge against its peer median, health and risk together.

    A health index alone invites the wrong argument: a
    bridge below its peers on health and above them on
    risk is the investment case, while one below on both
    may simply be old and quiet. The gap states both
    directions and refuses to benchmark against a peer
    group too small to have a median worth the name.
    """
    health = require_finite_range(health_index, "health_index", 0.0, 100.0)
    peer_health = require_finite_range(peer_median_health, "peer_median_health", 0.0, 100.0)
    risk = require_finite_range(risk_score, "risk_score", 0.0, 100.0)
    peer_risk = require_finite_range(peer_median_risk, "peer_median_risk", 0.0, 100.0)
    peers = require_count(peer_count, "peer_count", max_count=100_000, min_count=0)
    health_gap = health - peer_health
    risk_gap = risk - peer_risk
    state = first_failure_state(
        (peers < 5, "peer_group_too_small_to_benchmark"),
        (health_gap <= -10.0 and risk_gap >= 10.0, "worse_than_peers_on_both_axes"),
        (health_gap <= -10.0, "health_below_peers_risk_ordinary"),
        (risk_gap >= 10.0, "risk_above_peers_health_ordinary"),
        ok_state="in_line_with_peers",
    )
    return state_result(
        state,
        health_gap_points=round(health_gap, 2),
        risk_gap_points=round(risk_gap, 2),
        peer_count=peers,
    )
