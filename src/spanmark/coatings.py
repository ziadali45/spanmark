"""Protective coatings: register, breakdown readings, recoat planning.

A coating protects steel only while its film is intact. Each zone
carries the applied system and its expected life; breakdown readings
record the percentage of area showing rust or delamination, so the
recoat decision rests on measured film failure and age together,
not on either alone.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    parse_date,
    require_choice,
    require_code,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
)

COATING_SYSTEMS = (
    "zinc_rich_epoxy",
    "micaceous_iron_oxide",
    "polyurethane_topcoat",
    "galvanised",
    "metallised_zinc",
    "bituminous",
)
# Recoat planning rate per square metre, in cents, by system. Surface
# preparation dominates the price, so zinc systems cost more to redo.
RECOAT_CENTS_PER_M2 = {
    "zinc_rich_epoxy": 9_800,
    "micaceous_iron_oxide": 7_400,
    "polyurethane_topcoat": 6_900,
    "galvanised": 11_500,
    "metallised_zinc": 13_200,
    "bituminous": 4_600,
}
BREAKDOWN_ALERT_PCT = 5.0
RECOAT_SOON_DAYS = 730


def register_coating(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    zone: str,
    system: str,
    applied_on: str,
    expected_life_years: int,
    area_m2: float,
    dry_film_um: int,
    condition: int,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "code": require_code(code),
        "zone": require_text(zone, "zone"),
        "system": require_choice(system, "system", COATING_SYSTEMS),
        "applied_on": parse_date(applied_on, "applied_on").isoformat(),
        "expected_life_years": require_int_range(expected_life_years, "expected_life_years", 1, 60),
        "area_m2": require_positive(area_m2, "area_m2"),
        "dry_film_um": require_int_range(dry_film_um, "dry_film_um", 20, 2000),
        "condition": require_int_range(condition, "condition", 0, 9),
        "status": "in_service",
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        detail = str(values["code"])
        conflict = f"coating code {values['code']} already exists on bridge {bridge_id}"
        return store.create_unique("coatings", values, actor, "coating", detail, conflict)


def record_breakdown(
    store: Store,
    *,
    actor: str,
    coating_id: int,
    measured_on: str,
    breakdown_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "coating_id": coating_id,
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "breakdown_pct": require_finite_range(breakdown_pct, "breakdown_pct", 0.0, 100.0),
        "measured_by": require_text(measured_by, "measured_by"),
    }
    with store.transaction():
        coating = store.require_row("coatings", coating_id)
        if coating["status"] != "in_service":
            raise ValidationError("breakdown readings need an in-service coating")
        detail = f"coating {coating_id} breakdown {values['breakdown_pct']}%"
        return store.create_row("coating_readings", values, actor, "coating", detail, "reading")


def list_coatings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.rows("coatings", "code", "bridge_id = ?", (bridge_id,))


def recoat_due_on(applied_on: str, expected_life_years: int) -> str:
    applied = parse_date(applied_on, "applied_on")
    return add_months(applied, expected_life_years * 12).isoformat()
