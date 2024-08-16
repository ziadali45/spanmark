"""Deck lighting units and the light they actually deliver.

A bridge at night is read by its lighting: lane edges, joint
steps, and debris all announce themselves in reflected light or
not at all. Each unit therefore carries the illuminance its
stretch of deck requires, and survey readings record the average
and minimum lux measured on the surface plus how many lamps were
dark, because a bright average over a black gap is exactly the
pattern that hides a hazard until it is under the wheels.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    attention_summary,
    component_values,
    in_service_row,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_cents,
    require_choice,
    require_finite_range,
    require_horizon_years,
    require_int_range,
    require_positive,
    require_text,
)

LAMP_TYPES = ("led", "sodium", "metal_halide", "fluorescent")
# Minimum-to-average uniformity below this leaves pools of dark
# between columns; drivers adapt to the bright pool and lose the
# dark one, so uniformity is judged beside the average itself.
UNIFORMITY_ALERT = 0.4
_SPEC = RegisterSpec("lighting_units", "lighting_readings", "lighting unit", "lighting_unit")


def register_unit(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    lamp_type: str,
    column_height_m: float,
    wattage_w: int,
    required_lux: float,
    design_life_years: int,
    relamp_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        lamp_type=require_choice(lamp_type, "lamp_type", LAMP_TYPES),
        column_height_m=require_positive(column_height_m, "column_height_m", max_value=60.0),
        wattage_w=require_int_range(wattage_w, "wattage_w", 1, 2_000),
        required_lux=require_positive(required_lux, "required_lux", max_value=500.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        relamp_cost_cents=require_cents(relamp_cost_cents, "relamp_cost_cents"),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "lighting_units", values, actor, "lighting_unit", label="lighting unit"
    )


def record_survey(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    average_lux: float,
    minimum_lux: float,
    outages: int,
    measured_by: str,
) -> dict[str, Any]:
    average = require_finite_range(average_lux, "average_lux", 0.0, 1_000.0)
    minimum = require_finite_range(minimum_lux, "minimum_lux", 0.0, 1_000.0)
    if minimum > average:
        raise ValidationError("minimum_lux exceeds average_lux")
    values = reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        average_lux=average,
        minimum_lux=minimum,
        outages=require_int_range(outages, "outages", 0, 1_000),
    )
    detail = f"lighting unit {unit_id} surveyed at {average:g} lux average"
    return record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_units(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("lighting_units", bridge_id)


def transition_unit(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a lighting unit as replaced or removed; no return.

    A replacement column starts its own lamp-life clock; carrying
    the old unit's survey history across would credit new lamps
    with light they have not yet been measured delivering.
    """
    return transition_register(store, _SPEC, unit_id, actor, status)


_LATEST_SURVEY_SQL = """
SELECT u.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.average_lux AS average_lux,
       r.minimum_lux AS minimum_lux, r.outages AS outages
FROM lighting_units u
JOIN bridges b ON b.id = u.bridge_id
LEFT JOIN lighting_readings r ON r.id = (
    SELECT r2.id FROM lighting_readings r2
    WHERE r2.unit_id = u.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE u.status = 'in_service' AND (? IS NULL OR u.id = ?)
ORDER BY b.code, u.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    installed = parse_date(str(row["installed_on"]), "installed_on")
    day = parse_date(as_of, "as_of")
    age_years = (day - installed).days / 365.25
    design_life = int(row["design_life_years"])
    required = float(row["required_lux"])
    average = row["average_lux"]
    if average is None:
        uniformity = None
        outages = None
        margin = None
    else:
        uniformity = (
            round(float(row["minimum_lux"]) / float(average), 3) if float(average) > 0 else 0.0
        )
        outages = int(row["outages"])
        margin = round(float(average) - required, 1)
    if average is None:
        state = "no_reading"
    elif outages:
        state = "lamp_outage"
    elif float(average) < required:
        state = "under_lit"
    elif uniformity is not None and uniformity < UNIFORMITY_ALERT:
        state = "uneven_lighting"
    elif age_years > design_life:
        state = "end_of_life"
    else:
        state = "acceptable"
    assessed = assessed_identity(row, "unit_id", "lamp_type")
    assessed.update(
        {
            "location": row["location"],
            "required_lux": required,
            "average_lux": float(average) if average is not None else None,
            "minimum_lux": float(row["minimum_lux"]) if average is not None else None,
            "uniformity": uniformity,
            "lux_margin": margin,
            "outages": outages,
            "age_years": round(age_years, 2),
            "remaining_life_years": round(design_life - age_years, 2),
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def unit_assessment(store: Store, unit_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(store, "lighting_units", unit_id, _LATEST_SURVEY_SQL, "lighting unit")
    return _assess(row, as_of)


def lighting_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Units dark, dim, uneven, or past life, worst lux margin first."""
    rows = store.fetch_all(_LATEST_SURVEY_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("acceptable", "no_reading")]
    urgent.sort(
        key=lambda row: (
            float(row["lux_margin"]) if row["lux_margin"] is not None else 0.0,
            -int(row["outages"] or 0),
            int(row["unit_id"]),
        )
    )
    return attention_summary("units_checked", assessed, urgent)


def relamp_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Units to relamp within the horizon, costed by year.

    A unit enters when its design life runs out inside the
    horizon, or at once when a survey already shows it dark,
    under-lit, or uneven: failed light does not wait for the
    lamp's birthday, so that money lands in the current year.
    """
    horizon_years = require_horizon_years(horizon_years)
    horizon_end = life_due_on(as_of, "as_of", horizon_years)
    rows = store.fetch_all(_LATEST_SURVEY_SQL, (None, None))
    items: list[dict[str, Any]] = []
    for row in rows:
        assessed = _assess(row, as_of)
        life_due = life_due_on(
            str(row["installed_on"]), "installed_on", int(row["design_life_years"])
        )
        failed = assessed["state"] in ("lamp_outage", "under_lit", "uneven_lighting")
        if not failed and life_due > horizon_end:
            continue
        assessed["relamp_due_on"] = as_of if failed else life_due
        assessed["relamp_cents"] = int(row["relamp_cost_cents"])
        items.append(assessed)
    items.sort(key=lambda item: (str(item["relamp_due_on"]), int(item["unit_id"])))
    total, by_year = planning.costed_by_year(items, "relamp_due_on", "relamp_cents")
    return planning.programme_summary(as_of, horizon_years, "units_due", items, total, by_year)
