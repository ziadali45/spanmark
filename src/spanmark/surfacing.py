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

from spanmark import registers
from spanmark.geometry import braking_distance_m
from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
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
_SPEC = registers.RegisterSpec("surfacing_layers", "surfacing_readings", "surfacing layer")


register_layer = registers.component_register(
    _SPEC,
    (
        ("surface_type", registers.choice_field(SURFACE_TYPES)),
        ("area_m2", registers.positive_field(1_000_000.0)),
        ("thickness_mm", registers.positive_field(500.0)),
        ("design_life_years", registers.int_field(1, 60)),
        ("required_skid", registers.finite_field(20.0, 80.0)),
    ),
    dated_key="laid_on",
)

record_survey = registers.reading_recorder(
    _SPEC,
    "layer_id",
    (
        ("skid_resistance", registers.finite_field(0.0, 100.0)),
        ("rut_depth_mm", registers.finite_field(0.0, 100.0)),
        ("delamination_pct", registers.finite_field(0.0, 100.0)),
    ),
    lambda lid, values: f"surfacing layer {lid} surveyed at skid {values['skid_resistance']:g}",
)


# A resurfaced deck is a new layer with its own laying date;
# old surveys must not credit new aggregate with old polishing.
list_layers, transition_layer = registers.list_and_transition(_SPEC, "layer_id")


_LATEST_SURVEY_SQL = registers.latest_reading_sql(
    _SPEC, "layer_id", ("skid_resistance", "rut_depth_mm", "delamination_pct")
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "laid_on")
    design_life = int(row["design_life_years"])
    required = float(row["required_skid"])
    skid = row["skid_resistance"]
    rut = float(row["rut_depth_mm"]) if row["rut_depth_mm"] is not None else None
    delamination = float(row["delamination_pct"]) if row["delamination_pct"] is not None else None
    state = first_failure_state(
        (skid is not None and float(skid) < required, "skid_deficient"),
        (rut is not None and rut > RUT_ALERT_MM, "rutting_alert"),
        (delamination is not None and delamination > DELAMINATION_ALERT_PCT, "delamination_alert"),
        (age_years > design_life, "life_expired"),
        (skid is None, "no_reading"),
        (skid is not None and float(skid) < required + SKID_WATCH_MARGIN, "polishing_watch"),
        ok_state="sound",
    )
    return registers.identity_result(
        row,
        "layer_id",
        "surface_type",
        {
            "location": row["location"],
            "area_m2": float(row["area_m2"]),
            "thickness_mm": float(row["thickness_mm"]),
            "laid_on": row["laid_on"],
            **registers.life_fields(age_years, design_life),
            "design_life_years": design_life,
            "required_skid": required,
            "skid_resistance": float(skid) if skid is not None else None,
            "skid_margin": round(float(skid) - required, 1) if skid is not None else None,
            "rut_depth_mm": rut,
            "delamination_pct": delamination,
            "reading_on": row["reading_on"],
            "state": state,
        },
    )


# Resurfacing enters at design-life end, or at once when a
# survey shows skid deficiency, rutting, or debonding.
layer_assessment, surfacing_attention, resurfacing_programme = registers.dated_views(
    _SPEC,
    _LATEST_SURVEY_SQL,
    _assess,
    id_key="layer_id",
    checked_key="layers_checked",
    healthy_states=("sound", "no_reading"),
    margin_key="skid_margin",
    failed_states=("skid_deficient", "rutting_alert", "delamination_alert"),
    summary_key="layers_due",
    due_key="resurface_due_on",
    cents_key="resurface_cents",
    sort_key=lambda row: (
        registers.margin_or_zero(row, "skid_margin"),
        -float(row["rut_depth_mm"] or 0.0),
        int(row["layer_id"]),
    ),
    cost_cents=lambda row: round(
        float(row["area_m2"]) * RESURFACE_CENTS_PER_M2[str(row["surface_type"])]
    ),
    start_field="laid_on",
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
