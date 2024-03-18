"""Bridge risk ranking for capital planning.

Risk blends consequence (traffic, lanes, route role via length) with
likelihood signals (health, overdue inspection, rating expiry, open
severe defects). Weights are explicit so a planner can argue with
them; the ranking is a sorting aid, not a safety verdict.
"""

from __future__ import annotations

from typing import Any

from spanmark import reports, traffic
from spanmark.store import Store
from spanmark.validation import parse_date


def bridge_risk(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    day = parse_date(as_of, "as_of")
    bridge = store.require_row("bridges", bridge_id, "bridge")
    health = reports.bridge_health(store, bridge_id)
    exposure = traffic.exposure(store, bridge_id)
    overdue = store.fetch_one(
        "SELECT COUNT(*) AS n FROM inspections WHERE bridge_id = ? "
        "AND status IN ('scheduled', 'in_progress') AND due_on < ?",
        (bridge_id, day.isoformat()),
    )
    rating = store.fetch_one(
        "SELECT expires_on FROM load_ratings WHERE bridge_id = ? "
        "AND effective_on <= ? ORDER BY effective_on DESC, id DESC LIMIT 1",
        (bridge_id, day.isoformat()),
    )
    health_points = round(100.0 - float(health["health_index"]), 2)
    traffic_points = 0.0
    if exposure["counted"]:
        traffic_points = min(30.0, float(exposure["trucks_per_day"]) / 100.0)
    overdue_points = 15.0 if overdue is not None and int(overdue["n"]) > 0 else 0.0
    rating_points = 0.0
    if rating is None or parse_date(str(rating["expires_on"]), "expires_on") < day:
        rating_points = 20.0
    age = day.year - int(bridge["year_built"])
    age_points = min(15.0, max(0, age - 50) * 0.5)
    score = round(
        health_points + traffic_points + overdue_points + rating_points + age_points,
        2,
    )
    band = "high" if score >= 80 else "medium" if score >= 45 else "low"
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "risk_score": score,
        "band": band,
        "health_points": health_points,
        "traffic_points": round(traffic_points, 2),
        "overdue_points": overdue_points,
        "rating_points": rating_points,
        "age_points": age_points,
        "age_years": age,
    }


def risk_ranking(store: Store, *, as_of: str, limit: int = 50) -> list[dict[str, Any]]:
    bridges = store.fetch_all("SELECT id FROM bridges WHERE status != 'retired' ORDER BY code")
    ranked = [bridge_risk(store, int(row["id"]), as_of=as_of) for row in bridges]
    ranked.sort(key=lambda row: (-float(row["risk_score"]), str(row["bridge_code"])))
    return ranked[:limit]


def risk_bands(store: Store, *, as_of: str) -> dict[str, Any]:
    ranked = risk_ranking(store, as_of=as_of, limit=100000)
    bands = {"high": 0, "medium": 0, "low": 0}
    for row in ranked:
        bands[str(row["band"])] += 1
    return {"as_of": as_of, "bridges": len(ranked), **bands}
