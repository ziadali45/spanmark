"""Movable-span opening log: vessels passed and road delay caused.

Recording vessel, direction, open duration, and delay beyond the
planned window shows whether delays cluster by direction or fault.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_text,
    require_window,
    verdict_result,
)

DIRECTIONS = ("upstream", "downstream")
REASONS = ("scheduled", "vessel_request", "emergency", "maintenance", "test")
DELAY_ALERT_MINUTES = 15.0


def record_opening(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    opened_on: str,
    vessel: str,
    direction: str,
    duration_minutes: float,
    delay_minutes: float,
    reason: str,
    recorded_by: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "opened_on": parse_date(opened_on, "opened_on").isoformat(),
        "vessel": require_text(vessel, "vessel", max_length=120),
        "direction": require_choice(direction, "direction", DIRECTIONS),
        "duration_minutes": require_finite_range(
            duration_minutes, "duration_minutes", 0.0, 1_440.0
        ),
        "delay_minutes": require_finite_range(delay_minutes, "delay_minutes", 0.0, 1_440.0),
        "reason": require_choice(reason, "reason", REASONS),
        "recorded_by": require_text(recorded_by, "recorded_by", max_length=120),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        detail = f"{values['vessel']} {values['direction']}"
        return store.create_row("openings", values, actor, "opening", detail, "record")


def list_openings(
    store: Store,
    bridge_id: int,
    *,
    starts_on: str | None = None,
    ends_on: str | None = None,
) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    if starts_on is not None and ends_on is not None:
        starts, ends = require_window(starts_on, ends_on)
        return store.fetch_all(
            "SELECT * FROM openings WHERE bridge_id = ? "
            "AND opened_on BETWEEN ? AND ? ORDER BY opened_on, id",
            (bridge_id, starts.isoformat(), ends.isoformat()),
        )
    return store.fetch_all(
        "SELECT * FROM openings WHERE bridge_id = ? ORDER BY opened_on, id",
        (bridge_id,),
    )


def opening_summary(store: Store, bridge_id: int) -> dict[str, Any]:
    rows = list_openings(store, bridge_id)
    total_duration = sum(float(row["duration_minutes"]) for row in rows)
    total_delay = sum(float(row["delay_minutes"]) for row in rows)
    delayed = [row for row in rows if float(row["delay_minutes"]) > DELAY_ALERT_MINUTES]
    by_reason: dict[str, int] = {}
    for row in rows:
        by_reason[str(row["reason"])] = by_reason.get(str(row["reason"]), 0) + 1
    return verdict_result(
        (bool(delayed), "openings_delay_traffic"),
        ok_state="openings_without_material_delay",
        bridge_id=bridge_id,
        openings=len(rows),
        total_duration_minutes=round(total_duration, 1),
        mean_duration_minutes=round(total_duration / len(rows), 1) if rows else 0.0,
        total_delay_minutes=round(total_delay, 1),
        delayed_openings=len(delayed),
        worst_delay_minutes=max((float(row["delay_minutes"]) for row in rows), default=0.0),
        by_reason=by_reason,
    )


def fleet_opening_summary(store: Store) -> dict[str, Any]:
    """Opening burden across every bridge that opens."""
    bridges = store.fetch_all("SELECT id, code FROM bridges ORDER BY code")
    rows = []
    for bridge in bridges:
        summary = opening_summary(store, int(bridge["id"]))
        if summary["openings"]:
            rows.append({"bridge_code": bridge["code"], **summary})
    delayed_total = sum(int(row["delayed_openings"]) for row in rows)
    return verdict_result(
        (bool(delayed_total), "fleet_openings_delay_traffic"),
        ok_state="fleet_openings_smooth",
        bridges_opening=len(rows),
        openings=sum(int(row["openings"]) for row in rows),
        total_delay_minutes=round(sum(float(row["total_delay_minutes"]) for row in rows), 1),
        delayed_openings=delayed_total,
        bridges=rows,
    )


def delay_breakdown(store: Store, bridge_id: int) -> dict[str, Any]:
    """Delay burden split by direction and reason for one bridge."""
    rows = list_openings(store, bridge_id)
    breakdown: dict[str, dict[str, float]] = {}
    for row in rows:
        for facet in (f"direction:{row['direction']}", f"reason:{row['reason']}"):
            bucket = breakdown.setdefault(facet, {"openings": 0, "delay_minutes": 0.0})
            bucket["openings"] += 1
            bucket["delay_minutes"] += float(row["delay_minutes"])
    for bucket in breakdown.values():
        bucket["delay_minutes"] = round(bucket["delay_minutes"], 1)
        bucket["mean_delay_minutes"] = round(bucket["delay_minutes"] / bucket["openings"], 1)
    return verdict_result(
        (bool(breakdown), "delay_breakdown_stated"),
        ok_state="no_openings_to_break_down",
        bridge_id=bridge_id,
        facets=breakdown,
    )
