"""Deck surfacing layers: skid resistance, rutting, delamination.

The wearing course is the only part of a bridge every tyre touches,
and it fails in ways the structure below it does not: aggregate
polishes until wet braking lengthens, wheel paths rut until water
ponds in them, and the layer debonds from the waterproofing until
traffic peels it. Each layer therefore carries the skid resistance
its site category demands and the life it was laid for, so a survey
reading can be judged against both rather than against a generic
notion of worn.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    attention_summary,
    component_values,
    in_service_row,
    reading_values,
    record_reading,
    transition_component,
)
from spanmark.store import Store
from spanmark.validation import (
    life_due_on,
    parse_date,
    require_choice,
    require_finite_range,
    require_horizon_years,
    require_int_range,
    require_positive,
    require_text,
)

SURFACE_TYPES = (
    "asphaltic_concrete",
    "stone_mastic_asphalt",
    "hot_rolled_asphalt",
    "concrete",
    "epoxy_overlay",
    "polymer_modified_asphalt",
)
# Rutting deeper than this holds standing water in the wheel path
# at highway speed and starts steering vehicles, not just wearing.
RUT_ALERT_MM = 15.0
# Debonded area beyond this share of a layer rarely stays local:
# traffic works the edges and the patch grows between surveys.
DELAMINATION_ALERT_PCT = 10.0
# Skid resistance within this margin of the required value is one
# polishing season from deficient, so it is watched, not ignored.
SKID_WATCH_MARGIN = 5.0
# Resurfacing planning rate per square metre, in cents, by surface
# type. Thin epoxy overlays price like a coating; full-depth
# concrete replacement carries breaking out and disposal as well.
RESURFACE_CENTS_PER_M2 = {
    "asphaltic_concrete": 6_400,
    "stone_mastic_asphalt": 7_900,
    "hot_rolled_asphalt": 7_200,
    "concrete": 14_500,
    "epoxy_overlay": 9_800,
    "polymer_modified_asphalt": 8_600,
}
_SPEC = RegisterSpec("surfacing_layers", "surfacing_readings", "surfacing layer", "surfacing_layer")


def register_layer(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    surface_type: str,
    area_m2: float,
    thickness_mm: float,
    design_life_years: int,
    required_skid: float,
    laid_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        surface_type=require_choice(surface_type, "surface_type", SURFACE_TYPES),
        area_m2=require_positive(area_m2, "area_m2", max_value=1_000_000.0),
        thickness_mm=require_positive(thickness_mm, "thickness_mm", max_value=500.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        required_skid=require_finite_range(required_skid, "required_skid", 20.0, 80.0),
        laid_on=parse_date(laid_on, "laid_on").isoformat(),
    )
    return store.create_on_bridge(
        "surfacing_layers", values, actor, "surfacing_layer", label="surfacing layer"
    )


def record_survey(
    store: Store,
    *,
    actor: str,
    layer_id: int,
    measured_on: str,
    skid_resistance: float,
    rut_depth_mm: float,
    delamination_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    skid = require_finite_range(skid_resistance, "skid_resistance", 0.0, 100.0)
    values = reading_values(
        "layer_id",
        layer_id,
        measured_on,
        measured_by,
        skid_resistance=skid,
        rut_depth_mm=require_finite_range(rut_depth_mm, "rut_depth_mm", 0.0, 100.0),
        delamination_pct=require_finite_range(delamination_pct, "delamination_pct", 0.0, 100.0),
    )
    detail = f"surfacing layer {layer_id} surveyed at skid {skid:g}"
    return record_reading(store, _SPEC, layer_id, values, actor, detail)


def list_layers(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("surfacing_layers", bridge_id)


def transition_layer(store: Store, *, actor: str, layer_id: int, status: str) -> dict[str, Any]:
    """Retire a layer as replaced or removed; no return.

    A resurfaced deck is a new layer with its own laying date and
    skid history; splicing the old surveys onto it would credit
    the new aggregate with the old aggregate's polishing curve.
    """
    return transition_component(
        store, "surfacing_layers", layer_id, actor, status, "surfacing_layer"
    )


_LATEST_SURVEY_SQL = """
SELECT l.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.skid_resistance AS skid_resistance,
       r.rut_depth_mm AS rut_depth_mm, r.delamination_pct AS delamination_pct
FROM surfacing_layers l
JOIN bridges b ON b.id = l.bridge_id
LEFT JOIN surfacing_readings r ON r.id = (
    SELECT r2.id FROM surfacing_readings r2
    WHERE r2.layer_id = l.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE l.status = 'in_service' AND (? IS NULL OR l.id = ?)
ORDER BY b.code, l.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    laid = parse_date(str(row["laid_on"]), "laid_on")
    day = parse_date(as_of, "as_of")
    age_years = (day - laid).days / 365.25
    design_life = int(row["design_life_years"])
    required = float(row["required_skid"])
    skid = row["skid_resistance"]
    rut = float(row["rut_depth_mm"]) if row["rut_depth_mm"] is not None else None
    delamination = float(row["delamination_pct"]) if row["delamination_pct"] is not None else None
    if skid is not None and float(skid) < required:
        state = "skid_deficient"
    elif rut is not None and rut > RUT_ALERT_MM:
        state = "rutting_alert"
    elif delamination is not None and delamination > DELAMINATION_ALERT_PCT:
        state = "delamination_alert"
    elif age_years > design_life:
        state = "life_expired"
    elif skid is None:
        state = "no_reading"
    elif float(skid) < required + SKID_WATCH_MARGIN:
        state = "polishing_watch"
    else:
        state = "sound"
    assessed = assessed_identity(row, "layer_id", "surface_type")
    assessed.update(
        {
            "location": row["location"],
            "area_m2": float(row["area_m2"]),
            "thickness_mm": float(row["thickness_mm"]),
            "laid_on": row["laid_on"],
            "age_years": round(age_years, 2),
            "design_life_years": design_life,
            "remaining_life_years": round(design_life - age_years, 2),
            "required_skid": required,
            "skid_resistance": float(skid) if skid is not None else None,
            "skid_margin": round(float(skid) - required, 1) if skid is not None else None,
            "rut_depth_mm": rut,
            "delamination_pct": delamination,
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def layer_assessment(store: Store, layer_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(store, "surfacing_layers", layer_id, _LATEST_SURVEY_SQL, "surfacing layer")
    return _assess(row, as_of)


def surfacing_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Layers failing skid, rut, bond, or life limits, worst skid first."""
    rows = store.fetch_all(_LATEST_SURVEY_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("sound", "no_reading")]
    urgent.sort(
        key=lambda row: (
            float(row["skid_margin"]) if row["skid_margin"] is not None else 0.0,
            -float(row["rut_depth_mm"] or 0.0),
            int(row["layer_id"]),
        )
    )
    return attention_summary("layers_checked", assessed, urgent)


def resurfacing_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Layers to resurface within the horizon, costed by year.

    A layer enters the programme when its design life runs out
    inside the horizon, or sooner when a survey already shows it
    skid-deficient, rutted, or debonded: a failed surface does
    not wait for its birthday, so those layers fall due at once
    and their money lands in the current year.
    """
    horizon_years = require_horizon_years(horizon_years)
    horizon_end = life_due_on(as_of, "as_of", horizon_years)
    rows = store.fetch_all(_LATEST_SURVEY_SQL, (None, None))
    items: list[dict[str, Any]] = []
    for row in rows:
        assessed = _assess(row, as_of)
        life_due = life_due_on(str(row["laid_on"]), "laid_on", int(row["design_life_years"]))
        failed = assessed["state"] in (
            "skid_deficient",
            "rutting_alert",
            "delamination_alert",
        )
        if not failed and life_due > horizon_end:
            continue
        rate = RESURFACE_CENTS_PER_M2[str(row["surface_type"])]
        assessed["resurface_due_on"] = as_of if failed else life_due
        assessed["resurface_cents"] = round(float(row["area_m2"]) * rate)
        items.append(assessed)
    items.sort(key=lambda item: (str(item["resurface_due_on"]), int(item["layer_id"])))
    total, by_year = planning.costed_by_year(items, "resurface_due_on", "resurface_cents")
    return planning.programme_summary(as_of, horizon_years, "layers_due", items, total, by_year)
