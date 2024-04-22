"""Traffic exposure: counts, growth, and load exposure per bridge."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_choice, require_int_range

COUNT_METHODS = ("automatic", "manual", "estimate")


def record_count(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    counted_on: str,
    vehicles_per_day: int,
    trucks_pct: float,
    method: str,
) -> dict[str, Any]:
    if trucks_pct < 0 or trucks_pct > 100:
        raise ValidationError("trucks_pct must be between 0 and 100")
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "counted_on": parse_date(counted_on, "counted_on").isoformat(),
        "vehicles_per_day": require_int_range(vehicles_per_day, "vehicles_per_day", 0, 2_000_000),
        "trucks_pct": trucks_pct,
        "method": require_choice(method, "method", COUNT_METHODS),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        count_id = store.insert("traffic_counts", values)
        store.audit(actor, "count", "traffic_count", count_id, str(vehicles_per_day))
        return store.require_row("traffic_counts", count_id, "traffic count")


def latest_count(store: Store, bridge_id: int) -> dict[str, Any] | None:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_one(
        "SELECT * FROM traffic_counts WHERE bridge_id = ? "
        "ORDER BY counted_on DESC, id DESC LIMIT 1",
        (bridge_id,),
    )


def exposure(store: Store, bridge_id: int) -> dict[str, Any]:
    """Daily truck crossings from the latest count, or an explicit gap."""
    bridge = store.require_row("bridges", bridge_id, "bridge")
    latest = latest_count(store, bridge_id)
    if latest is None:
        return {
            "bridge_id": bridge_id,
            "bridge_code": bridge["code"],
            "counted": False,
            "trucks_per_day": None,
        }
    trucks = round(int(latest["vehicles_per_day"]) * float(latest["trucks_pct"]) / 100.0, 1)
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "counted": True,
        "counted_on": latest["counted_on"],
        "vehicles_per_day": latest["vehicles_per_day"],
        "trucks_pct": latest["trucks_pct"],
        "trucks_per_day": trucks,
    }


def busiest_bridges(store: Store, *, limit: int = 10) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.route, t.vehicles_per_day, t.trucks_pct,
               t.counted_on
        FROM bridges b
        JOIN traffic_counts t ON t.id = (
            SELECT t2.id FROM traffic_counts t2
            WHERE t2.bridge_id = b.id
            ORDER BY t2.counted_on DESC, t2.id DESC LIMIT 1
        )
        ORDER BY t.vehicles_per_day DESC, b.code
        LIMIT ?
        """,
        (limit,),
    )


def count_growth(store: Store, bridge_id: int) -> dict[str, Any]:
    """Change between first and latest count, annualised."""
    store.require_row("bridges", bridge_id, "bridge")
    rows = store.fetch_all(
        "SELECT * FROM traffic_counts WHERE bridge_id = ? ORDER BY counted_on, id",
        (bridge_id,),
    )
    if len(rows) < 2:
        return {"bridge_id": bridge_id, "counts": len(rows), "growth_pct": None}
    first, last = rows[0], rows[-1]
    years = (
        parse_date(str(last["counted_on"]), "counted_on")
        - parse_date(str(first["counted_on"]), "counted_on")
    ).days / 365.25
    if years <= 0 or int(first["vehicles_per_day"]) == 0:
        return {"bridge_id": bridge_id, "counts": len(rows), "growth_pct": None}
    total = (
        100.0
        * (int(last["vehicles_per_day"]) - int(first["vehicles_per_day"]))
        / int(first["vehicles_per_day"])
    )
    return {
        "bridge_id": bridge_id,
        "counts": len(rows),
        "years": round(years, 2),
        "growth_pct": round(total, 2),
        "annual_growth_pct": round(total / years, 2),
    }
