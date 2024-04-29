"""Replacement value and lifecycle cost estimates.

Unit rates per square metre of deck by structure type are planning
figures, stated in one table so they can be challenged and updated.
Depreciated value scales replacement cost by the health index.
Network totals group span lengths by bridge and structure type in
SQL and join the shared health query, so valuing the network costs
three statements however many bridges it holds.
"""

from __future__ import annotations

import json
from typing import Any

from spanmark import reports
from spanmark.errors import NotFoundError, ValidationError
from spanmark.store import Store

# Planning unit rates, cents per square metre of deck area.
UNIT_RATES_CENTS: dict[str, int] = {
    "beam": 450_000,
    "truss": 650_000,
    "arch": 700_000,
    "cable_stayed": 900_000,
    "suspension": 1_100_000,
    "slab": 380_000,
    "culvert": 250_000,
}
DEFAULT_RATE_CENTS = 500_000
ANNUAL_MAINTENANCE_PCT = 0.8


def _value(
    bridge: dict[str, Any], span_lengths: list[tuple[str, float]], health_index: float
) -> dict[str, Any]:
    width = float(bridge["width_m"])
    if span_lengths:
        value = sum(
            length * width * UNIT_RATES_CENTS.get(structure_type, DEFAULT_RATE_CENTS)
            for structure_type, length in span_lengths
        )
        basis = "spans"
    else:
        value = float(bridge["length_m"]) * width * DEFAULT_RATE_CENTS
        basis = "bridge_length_default_rate"
    return {
        "bridge_id": int(bridge["id"]),
        "bridge_code": bridge["code"],
        "basis": basis,
        "deck_area_m2": round(float(bridge["length_m"]) * width, 2),
        "replacement_cents": round(value),
        "depreciated_cents": round(value * health_index / 100.0),
        "health_index": health_index,
        "annual_maintenance_cents": round(value * ANNUAL_MAINTENANCE_PCT / 100.0),
    }


def bridge_values(store: Store, bridge_ids: list[int] | None) -> list[dict[str, Any]]:
    """Replacement values for the chosen bridges (network when None)."""
    encoded = json.dumps(bridge_ids) if bridge_ids is not None else None
    bridges = store.fetch_all(
        "SELECT id, code, length_m, width_m FROM bridges "
        "WHERE (? IS NULL OR id IN (SELECT value FROM json_each(?))) "
        "AND (? = 1 OR status != 'retired') ORDER BY code",
        (encoded, encoded, 1 if bridge_ids is not None else 0),
    )
    grouped = store.fetch_all(
        "SELECT bridge_id, structure_type, SUM(length_m) AS length_m FROM spans "
        "WHERE (? IS NULL OR bridge_id IN (SELECT value FROM json_each(?))) "
        "GROUP BY bridge_id, structure_type",
        (encoded, encoded),
    )
    spans_by_bridge: dict[int, list[tuple[str, float]]] = {}
    for row in grouped:
        spans_by_bridge.setdefault(int(row["bridge_id"]), []).append(
            (str(row["structure_type"]), float(row["length_m"]))
        )
    health = {
        int(row["bridge_id"]): float(row["health_index"])
        for row in reports.health_rows(store, bridge_ids)
    }
    return [
        _value(bridge, spans_by_bridge.get(int(bridge["id"]), []), health[int(bridge["id"])])
        for bridge in bridges
    ]


def replacement_value(store: Store, bridge_id: int) -> dict[str, Any]:
    values = bridge_values(store, [bridge_id])
    if not values:
        raise NotFoundError(f"bridge {bridge_id} not found")
    return values[0]


def network_value(store: Store) -> dict[str, Any]:
    values = bridge_values(store, None)
    return {
        "bridges": len(values),
        "replacement_cents": sum(int(row["replacement_cents"]) for row in values),
        "depreciated_cents": sum(int(row["depreciated_cents"]) for row in values),
        "annual_maintenance_cents": sum(int(row["annual_maintenance_cents"]) for row in values),
    }


def lifecycle_cost(
    store: Store, bridge_id: int, *, years: int, discount_pct: float = 3.0
) -> dict[str, Any]:
    """Present value of annual maintenance over a horizon."""
    if years < 1 or years > 100:
        raise ValidationError("years must be between 1 and 100")
    if discount_pct < 0 or discount_pct > 20:
        raise ValidationError("discount_pct must be between 0 and 20")
    value = replacement_value(store, bridge_id)
    annual = int(value["annual_maintenance_cents"])
    rate = discount_pct / 100.0
    present = sum(annual / (1.0 + rate) ** year for year in range(1, years + 1))
    return {
        "bridge_id": bridge_id,
        "years": years,
        "discount_pct": discount_pct,
        "annual_maintenance_cents": annual,
        "undiscounted_cents": annual * years,
        "present_value_cents": round(present),
    }
