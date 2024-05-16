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


def _assess(coating: dict[str, Any], latest_pct: float | None, as_of: str) -> dict[str, Any]:
    due = recoat_due_on(str(coating["applied_on"]), int(coating["expected_life_years"]))
    remaining = (parse_date(due, "due_on") - parse_date(as_of, "as_of")).days
    if latest_pct is not None and latest_pct >= BREAKDOWN_ALERT_PCT:
        state = "breakdown_alert"
    elif remaining < 0:
        state = "overdue"
    elif remaining <= RECOAT_SOON_DAYS:
        state = "recoat_soon"
    else:
        state = "in_life"
    rate = RECOAT_CENTS_PER_M2[str(coating["system"])]
    return {
        "coating_id": coating["id"],
        "bridge_id": coating["bridge_id"],
        "code": coating["code"],
        "zone": coating["zone"],
        "system": coating["system"],
        "state": state,
        "recoat_due_on": due,
        "remaining_days": remaining,
        "latest_breakdown_pct": latest_pct,
        "area_m2": coating["area_m2"],
        "recoat_cents": round(float(coating["area_m2"]) * rate),
    }


def coating_assessment(store: Store, coating_id: int, *, as_of: str) -> dict[str, Any]:
    coating = store.require_row("coatings", coating_id)
    latest = store.fetch_one(
        "SELECT breakdown_pct FROM coating_readings WHERE coating_id = ? "
        "ORDER BY measured_on DESC, id DESC LIMIT 1",
        (coating_id,),
    )
    pct = float(latest["breakdown_pct"]) if latest is not None else None
    return _assess(coating, pct, as_of)


def recoat_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Zones needing recoat within the horizon, costed by year.

    One query fetches every in-service coating with its latest
    breakdown reading; grouping by due year happens over those rows.
    """
    if horizon_years < 0 or horizon_years > 50:
        raise ValidationError("horizon_years must be between 0 and 50")
    rows = store.fetch_all(
        """
        SELECT c.*, (
            SELECT r.breakdown_pct FROM coating_readings r
            WHERE r.coating_id = c.id
            ORDER BY r.measured_on DESC, r.id DESC LIMIT 1
        ) AS latest_pct
        FROM coatings c
        WHERE c.status = 'in_service'
        ORDER BY c.bridge_id, c.code
        """
    )
    horizon_end = add_months(parse_date(as_of, "as_of"), horizon_years * 12).isoformat()
    items: list[dict[str, Any]] = []
    by_year: dict[str, int] = {}
    for row in rows:
        latest = row.pop("latest_pct")
        assessed = _assess(row, float(latest) if latest is not None else None, as_of)
        if assessed["state"] == "breakdown_alert" or assessed["recoat_due_on"] <= horizon_end:
            items.append(assessed)
            year = str(assessed["recoat_due_on"])[:4]
            by_year[year] = by_year.get(year, 0) + int(assessed["recoat_cents"])
    items.sort(key=lambda item: (str(item["recoat_due_on"]), int(item["coating_id"])))
    return {
        "as_of": as_of,
        "horizon_years": horizon_years,
        "zones_due": len(items),
        "total_cents": sum(int(item["recoat_cents"]) for item in items),
        "by_year_cents": dict(sorted(by_year.items())),
        "items": items,
    }
