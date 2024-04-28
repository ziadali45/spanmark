"""Inspection programme cost estimation.

Planning rates per inspection kind, scaled by bridge length so a
long crossing costs more to inspect than a short culvert bridge.
Rates are planning figures, not quotes. The programme total reads
every non-retired bridge in one query instead of re-reading each
bridge through the single-bridge estimator.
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


def _require_kind(kind: str) -> None:
    if kind not in INSPECTION_KINDS:
        raise ValidationError(f"kind must be one of {', '.join(INSPECTION_KINDS)}")


def _estimate(bridge: dict[str, Any], kind: str) -> dict[str, Any]:
    length = float(bridge["length_m"])
    base = BASE_CENTS[kind]
    per_metre = PER_METRE_CENTS[kind]
    return {
        "bridge_id": int(bridge["id"]),
        "bridge_code": bridge["code"],
        "kind": kind,
        "length_m": length,
        "base_cents": base,
        "per_metre_cents": per_metre,
        "estimated_cents": round(base + per_metre * length),
    }


def estimate_inspection(store: Store, bridge_id: int, *, kind: str) -> dict[str, Any]:
    _require_kind(kind)
    return _estimate(store.require_row("bridges", bridge_id, "bridge"), kind)


def programme_cost(store: Store, *, kind: str) -> dict[str, Any]:
    _require_kind(kind)
    bridges = store.fetch_all(
        "SELECT id, code, length_m FROM bridges WHERE status != 'retired' ORDER BY code"
    )
    items = [_estimate(bridge, kind) for bridge in bridges]
    return {
        "kind": kind,
        "bridges": len(items),
        "total_estimated_cents": sum(int(item["estimated_cents"]) for item in items),
        "items": items,
    }
