"""Replacement value and lifecycle cost estimates.

Unit rates per square metre of deck by structure type are planning
figures, stated in one table so they can be challenged and updated.
Depreciated value scales replacement cost by the health index.
"""

from __future__ import annotations

from typing import Any

from spanmark import reports
from spanmark.errors import ValidationError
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


def replacement_value(store: Store, bridge_id: int) -> dict[str, Any]:
    bridge = store.require_row("bridges", bridge_id, "bridge")
    spans = store.fetch_all(
        "SELECT structure_type, length_m FROM spans WHERE bridge_id = ?",
        (bridge_id,),
    )
    width = float(bridge["width_m"])
    if spans:
        value = sum(
            float(span["length_m"])
            * width
            * UNIT_RATES_CENTS.get(str(span["structure_type"]), DEFAULT_RATE_CENTS)
            for span in spans
        )
        basis = "spans"
    else:
        value = float(bridge["length_m"]) * width * DEFAULT_RATE_CENTS
        basis = "bridge_length_default_rate"
    health = reports.bridge_health(store, bridge_id)
    depreciated = value * float(health["health_index"]) / 100.0
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "basis": basis,
        "deck_area_m2": round(float(bridge["length_m"]) * width, 2),
        "replacement_cents": round(value),
        "depreciated_cents": round(depreciated),
        "health_index": health["health_index"],
        "annual_maintenance_cents": round(value * ANNUAL_MAINTENANCE_PCT / 100.0),
    }


def network_value(store: Store) -> dict[str, Any]:
    bridges = store.fetch_all("SELECT id FROM bridges WHERE status != 'retired' ORDER BY code")
    values = [replacement_value(store, int(row["id"])) for row in bridges]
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
