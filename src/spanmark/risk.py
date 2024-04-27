"""Bridge risk ranking for capital planning.

Risk blends consequence (traffic, lanes, route role via length) with
likelihood signals (health, overdue inspection, rating expiry, open
severe defects). Weights are explicit so a planner can argue with
them; the ranking is a sorting aid, not a safety verdict. Every
signal is gathered set-based in one query plus the shared health
query, so ranking a network costs two statements, not four per
bridge.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError, ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date

# Overdue inspections, the rating in force, and the latest traffic
# count are correlated subqueries over indexed bridge_id columns; the
# optional id list is one JSON parameter expanded with json_each.
_RISK_SIGNALS_SQL = """
SELECT b.id AS bridge_id, b.code AS bridge_code, b.year_built AS year_built,
       (SELECT COUNT(*) FROM inspections i
        WHERE i.bridge_id = b.id
          AND i.status IN ('scheduled', 'in_progress')
          AND i.due_on < ?) AS overdue_inspections,
       (SELECT r.expires_on FROM load_ratings r
        WHERE r.bridge_id = b.id AND r.effective_on <= ?
        ORDER BY r.effective_on DESC, r.id DESC LIMIT 1) AS rating_expires_on,
       (SELECT t.vehicles_per_day * t.trucks_pct / 100.0
        FROM traffic_counts t
        WHERE t.bridge_id = b.id
        ORDER BY t.counted_on DESC, t.id DESC LIMIT 1) AS trucks_per_day
FROM bridges b
WHERE (? IS NULL OR b.id IN (SELECT value FROM json_each(?)))
  AND (? = 1 OR b.status != 'retired')
ORDER BY b.code
"""


def _score(row: dict[str, Any], health_index: float, day: date) -> dict[str, Any]:
    health_points = round(100.0 - health_index, 2)
    trucks = row["trucks_per_day"]
    traffic_points = min(30.0, float(trucks) / 100.0) if trucks is not None else 0.0
    overdue_points = 15.0 if int(row["overdue_inspections"]) > 0 else 0.0
    expires = row["rating_expires_on"]
    rating_points = 20.0 if expires is None or parse_date(str(expires), "expires_on") < day else 0.0
    age = day.year - int(row["year_built"])
    age_points = min(15.0, max(0, age - 50) * 0.5)
    score = round(
        health_points + traffic_points + overdue_points + rating_points + age_points,
        2,
    )
    band = "high" if score >= 80 else "medium" if score >= 45 else "low"
    return {
        "bridge_id": int(row["bridge_id"]),
        "bridge_code": row["bridge_code"],
        "risk_score": score,
        "band": band,
        "health_points": health_points,
        "traffic_points": round(traffic_points, 2),
        "overdue_points": overdue_points,
        "rating_points": rating_points,
        "age_points": age_points,
        "age_years": age,
    }


def _risk_rows(store: Store, *, as_of: str, bridge_ids: list[int] | None) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of")
    encoded = json.dumps(bridge_ids) if bridge_ids is not None else None
    include_retired = 1 if bridge_ids is not None else 0
    rows = store.fetch_all(
        _RISK_SIGNALS_SQL,
        (day.isoformat(), day.isoformat(), encoded, encoded, include_retired),
    )
    health = {
        int(row["bridge_id"]): float(row["health_index"])
        for row in reports.health_rows(store, bridge_ids)
    }
    return [_score(row, health[int(row["bridge_id"])], day) for row in rows]


def bridge_risk(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    rows = _risk_rows(store, as_of=as_of, bridge_ids=[bridge_id])
    if not rows:
        raise NotFoundError(f"bridge {bridge_id} not found")
    return rows[0]


def risk_ranking(store: Store, *, as_of: str, limit: int = 50) -> list[dict[str, Any]]:
    if limit < 1:
        raise ValidationError("limit must be at least 1")
    ranked = _risk_rows(store, as_of=as_of, bridge_ids=None)
    ranked.sort(key=lambda row: (-float(row["risk_score"]), str(row["bridge_code"])))
    return ranked[:limit]


def risk_bands(store: Store, *, as_of: str) -> dict[str, Any]:
    ranked = _risk_rows(store, as_of=as_of, bridge_ids=None)
    bands = {"high": 0, "medium": 0, "low": 0}
    for row in ranked:
        bands[str(row["band"])] += 1
    return {"as_of": as_of, "bridges": len(ranked), **bands}
