"""Protective coatings: register, breakdown readings, recoat planning.

A coating protects steel only while its film is intact. Each zone
carries the applied system and its expected life; breakdown readings
record the percentage of area showing rust or delamination, so the
recoat decision rests on measured film failure and age together,
not on either alone.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning
from spanmark.readings import reading_summary, validated_readings
from spanmark.registers import (
    RegisterSpec,
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    utilisation_state,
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
_SPEC = RegisterSpec("coatings", "coating_readings", "coating", "coating")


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
    values = component_values(
        bridge_id,
        code,
        condition,
        zone,
        applied_on,
        system=require_choice(system, "system", COATING_SYSTEMS),
        expected_life_years=require_int_range(expected_life_years, "expected_life_years", 1, 60),
        area_m2=require_positive(area_m2, "area_m2"),
        dry_film_um=require_int_range(dry_film_um, "dry_film_um", 20, 2000),
        place_key="zone",
        dated_key="applied_on",
    )
    return store.create_on_bridge("coatings", values, actor, "coating", label="coating")


def record_breakdown(
    store: Store,
    *,
    actor: str,
    coating_id: int,
    measured_on: str,
    breakdown_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    values = reading_values(
        "coating_id",
        coating_id,
        measured_on,
        measured_by,
        breakdown_pct=require_finite_range(breakdown_pct, "breakdown_pct", 0.0, 100.0),
    )
    detail = f"coating {coating_id} breakdown {values['breakdown_pct']}%"
    return record_reading(store, _SPEC, coating_id, values, actor, detail)


def list_coatings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("coatings", bridge_id)


def transition_coating(store: Store, *, actor: str, coating_id: int, status: str) -> dict[str, Any]:
    """Retire a coating zone as replaced or removed; no return.

    Recoating a zone registers a fresh entry with its own applied
    date and expected life, so breakdown history never mixes two
    paint systems. A retired zone leaves the recoat programme.
    """
    return transition_register(store, _SPEC, coating_id, actor, status)


def recoat_due_on(applied_on: str, expected_life_years: int) -> str:
    return life_due_on(applied_on, "applied_on", expected_life_years)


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
    breakdown reading; a breakdown alert enters at once, the
    rest by remaining life inside the horizon.
    """
    rows = store.rows_with_latest("coatings", "coating_readings", "coating_id", "breakdown_pct")
    assessed = [
        _assess(row, float(row["latest_value"]) if row["latest_value"] is not None else None, as_of)
        for row in rows
    ]
    return planning.due_programme(
        assessed,
        as_of=as_of,
        horizon_years=horizon_years,
        remaining_key="remaining_days",
        due_key="recoat_due_on",
        cents_key="recoat_cents",
        summary_key="zones_due",
        failed_states=("breakdown_alert",),
        sort_key="coating_id",
    )


# Dry-film acceptance: the mean must reach specification, no
# reading may fall below four fifths of it, and only a small
# share may sit between that floor and the specification.
DFT_MINIMUM_SHARE = 0.8
DFT_BELOW_SPEC_SHARE = 0.2


def dry_film_statistics(readings_um: list[float], specified_um: float) -> dict[str, Any]:
    """Judge a set of dry-film thickness readings against spec.

    A single gauge reading proves nothing about a zone; the
    mean, the minimum, and the share below specification
    together decide whether the film that was paid for is the
    film that is on the steel.
    """
    specified = require_positive(specified_um, "specified_um", max_value=2_000.0)
    readings = validated_readings(readings_um, "readings_um", low=0.0, high=3_000.0)
    summary = reading_summary(readings)
    below = sum(1 for reading in readings if reading < specified)
    below_floor = sum(1 for reading in readings if reading < DFT_MINIMUM_SHARE * specified)
    state = first_failure_state(
        (summary["mean"] < specified or bool(below_floor), "reject"),
        (below / len(readings) > DFT_BELOW_SPEC_SHARE, "marginal"),
        ok_state="accept",
    )
    return {
        "readings": summary["readings"],
        "specified_um": specified,
        "mean_um": summary["mean"],
        "minimum_um": summary["minimum"],
        "maximum_um": summary["maximum"],
        "std_dev_um": summary["std_dev"],
        "below_spec": below,
        "below_floor": below_floor,
        "state": state,
    }


# Pull-off adhesion below this, MPa, means the coating system
# is leaving the steel whatever its thickness readings say.
ADHESION_MINIMUM_MPA = 5.0


def adhesion_assessment(readings_mpa: list[float]) -> dict[str, Any]:
    """Judge pull-off adhesion readings against the minimum.

    Thickness without adhesion is a film waiting to sheet
    off; the minimum reading governs because failure starts
    at the weakest dolly, not the average one.
    """
    readings = validated_readings(readings_mpa, "readings_mpa", low=0.0, high=50.0)
    summary = reading_summary(readings)
    state = utilisation_state(
        ADHESION_MINIMUM_MPA / float(summary["minimum"]) if summary["minimum"] else float("inf"),
        over_state="adhesion_failed",
        low_margin_state="adhesion_marginal",
        alert=ADHESION_MINIMUM_MPA / (ADHESION_MINIMUM_MPA * 1.25),
    )
    return {
        "readings": summary["readings"],
        "mean_mpa": summary["mean"],
        "minimum_mpa": summary["minimum"],
        "state": state,
    }
