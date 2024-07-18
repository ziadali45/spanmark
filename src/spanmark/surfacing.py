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

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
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
    return store.create_reading(
        "surfacing_layers",
        layer_id,
        "surfacing layer",
        "surfacing_readings",
        values,
        actor,
        "surfacing_layer",
        detail,
        "reading",
    )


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
