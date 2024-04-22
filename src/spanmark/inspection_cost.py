"""Inspection programme cost estimation.

Planning rates per inspection kind, scaled by bridge length so a
long crossing costs more to inspect than a short culvert bridge.
Rates are planning figures, not quotes.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.inspections import INSPECTION_KINDS
from spanmark.store import Store

# Base cost in cents plus cents per metre of bridge length.
BASE_CENTS: dict[str, int] = {
    "routine": 250_000,
    "in_depth": 900_000,
    "underwater": 1_400_000,
    "fracture_critical": 1_100_000,
    "damage": 600_000,
}
PER_METRE_CENTS: dict[str, int] = {
    "routine": 1_500,
    "in_depth": 6_000,
    "underwater": 9_000,
    "fracture_critical": 7_500,
    "damage": 3_500,
}


def estimate_inspection(store: Store, bridge_id: int, *, kind: str) -> dict[str, Any]:
    if kind not in INSPECTION_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(INSPECTION_KINDS)}")
    bridge = store.require_row("bridges", bridge_id, "bridge")
    length = float(bridge["length_m"])
    base = BASE_CENTS[kind]
    per_metre = PER_METRE_CENTS[kind]
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "kind": kind,
        "length_m": length,
        "base_cents": base,
        "per_metre_cents": per_metre,
        "estimated_cents": round(base + per_metre * length),
    }


def programme_cost(store: Store, *, kind: str) -> dict[str, Any]:
    if kind not in INSPECTION_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(INSPECTION_KINDS)}")
    bridges = store.fetch_all("SELECT id FROM bridges WHERE status != 'retired' ORDER BY code")
    items = [estimate_inspection(store, int(row["id"]), kind=kind) for row in bridges]
    return {
        "kind": kind,
        "bridges": len(items),
        "total_estimated_cents": sum(int(item["estimated_cents"]) for item in items),
        "items": items,
    }
