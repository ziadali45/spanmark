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
from spanmark.geometry import braking_distance_m
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_identity,
    assessment_on,
    attention_on,
    component_values,
    latest_reading_sql,
    life_fields,
    margin_or_zero,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    GRAVITY_M_S2,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    utilisation_state,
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
        location,
        laid_on,
        surface_type=require_choice(surface_type, "surface_type", SURFACE_TYPES),
        area_m2=require_positive(area_m2, "area_m2", max_value=1_000_000.0),
        thickness_mm=require_positive(thickness_mm, "thickness_mm", max_value=500.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        required_skid=require_finite_range(required_skid, "required_skid", 20.0, 80.0),
        dated_key="laid_on",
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
    return transition_register(store, _SPEC, layer_id, actor, status)


_LATEST_SURVEY_SQL = latest_reading_sql(
    _SPEC, "layer_id", ("skid_resistance", "rut_depth_mm", "delamination_pct")
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "laid_on")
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
            **life_fields(age_years, design_life),
            "design_life_years": design_life,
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
    return assessment_on(store, _SPEC, _LATEST_SURVEY_SQL, _assess, layer_id, as_of)


def surfacing_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Layers failing skid, rut, bond, or life limits, worst skid first."""
    return attention_on(
        store,
        _LATEST_SURVEY_SQL,
        _assess,
        as_of,
        checked_key="layers_checked",
        healthy_states=("sound", "no_reading"),
        sort_key=lambda row: (
            margin_or_zero(row, "skid_margin"),
            -float(row["rut_depth_mm"] or 0.0),
            int(row["layer_id"]),
        ),
    )


def resurfacing_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Layers to resurface within the horizon, costed by year.

    A layer enters the programme when its design life runs out
    inside the horizon, or sooner when a survey already shows it
    skid-deficient, rutted, or debonded: a failed surface does
    not wait for its birthday, so those layers fall due at once
    and their money lands in the current year.
    """
    return planning.register_programme(
        store.fetch_all(_LATEST_SURVEY_SQL, (None, None)),
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("skid_deficient", "rutting_alert", "delamination_alert"),
        start_field="laid_on",
        life_field="design_life_years",
        due_key="resurface_due_on",
        cents_key="resurface_cents",
        cost_cents=lambda row: round(
            float(row["area_m2"]) * RESURFACE_CENTS_PER_M2[str(row["surface_type"])]
        ),
        id_key="layer_id",
        summary_key="layers_due",
    )


def wet_braking_distance_m(*, speed_kmh: float, skid_resistance: float) -> float:
    """Wet braking distance implied by a skid resistance value.

    Skid resistance is a friction coefficient in hundredths;
    braking distance is speed squared over twice the friction
    deceleration. The same surface that feels adequate at
    urban speed is a long slide at highway speed, which is
    why required skid rises with site category.
    """
    skid = require_finite_range(skid_resistance, "skid_resistance", 1.0, 100.0)
    return braking_distance_m(speed_kmh, GRAVITY_M_S2 * skid / 100.0)


def skid_life_assessment(
    *,
    current_skid: float,
    required_skid: float,
    polishing_per_year: float,
    speed_kmh: float,
) -> dict[str, Any]:
    """Years until polishing takes skid below the required value."""
    current = require_finite_range(current_skid, "current_skid", 0.0, 100.0)
    required = require_finite_range(required_skid, "required_skid", 20.0, 80.0)
    polishing = require_positive(polishing_per_year, "polishing_per_year", max_value=20.0)
    years = max((current - required) / polishing, 0.0)
    return {
        "current_skid": current,
        "required_skid": required,
        "years_to_required": round(years, 2),
        "wet_braking_distance_m": wet_braking_distance_m(
            speed_kmh=speed_kmh, skid_resistance=max(current, 1.0)
        ),
        "state": "skid_deficient" if current < required else "acceptable",
    }


def aquaplaning_speed_kmh(*, tyre_pressure_kpa: float, water_depth_mm: float) -> float:
    """Speed at which a tyre rides up on standing water.

    Dynamic aquaplaning speed grows with tyre pressure and
    falls as water deepens; texture depth and drainage decide
    whether that water is there to ride on.
    """
    pressure = require_positive(tyre_pressure_kpa, "tyre_pressure_kpa", max_value=1_000.0)
    depth = require_finite_range(water_depth_mm, "water_depth_mm", 0.0, 100.0)
    base = 63.0 * float((pressure / 220.0) ** 0.5)
    return round(base / (1.0 + 0.15 * depth), 2)


def aquaplaning_assessment(
    *,
    speed_kmh: float,
    tyre_pressure_kpa: float,
    water_depth_mm: float,
) -> dict[str, Any]:
    """Screen traffic speed against aquaplaning onset."""
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 200.0)
    onset = aquaplaning_speed_kmh(
        tyre_pressure_kpa=tyre_pressure_kpa, water_depth_mm=water_depth_mm
    )
    state = utilisation_state(speed / onset, over_state="aquaplaning_risk", alert=0.85)
    return {
        "speed_kmh": speed,
        "aquaplaning_speed_kmh": onset,
        "state": state,
    }
