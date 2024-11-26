"""Deck drainage: gullies, scuppers, and carrier pipes.

Standing water on a deck is a safety and durability problem: it
hides surface defects, feeds corrosion at joints, and aquaplanes
traffic. Each asset records the catchment it drains and its
hydraulic capacity, so the design-storm check is arithmetic — the
rational method, Q = C * i * A — reduced by the latest measured
blockage.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    utilisation_state,
)

DRAINAGE_KINDS = ("gully", "scupper", "carrier_pipe", "channel", "outfall")
# Design storm intensity for the capacity check, mm per hour. A
# 1-in-10-year short-duration storm for temperate lowland roads.
DESIGN_STORM_MM_H = 50.0
BLOCKAGE_ALERT_PCT = 40.0
_SPEC = RegisterSpec("drainage_assets", "drainage_readings", "drainage asset", "drainage_asset")


def register_drainage(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    kind: str,
    location: str,
    catchment_m2: float,
    runoff_coefficient: float,
    capacity_l_s: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        kind=require_choice(kind, "kind", DRAINAGE_KINDS),
        catchment_m2=require_positive(catchment_m2, "catchment_m2"),
        runoff_coefficient=require_finite_range(
            runoff_coefficient, "runoff_coefficient", 0.05, 1.0
        ),
        capacity_l_s=require_positive(capacity_l_s, "capacity_l_s"),
    )
    return store.create_on_bridge(
        "drainage_assets", values, actor, "drainage_asset", label="drainage"
    )


def record_blockage(
    store: Store,
    *,
    actor: str,
    drainage_id: int,
    measured_on: str,
    blockage_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    values = reading_values(
        "drainage_id",
        drainage_id,
        measured_on,
        measured_by,
        blockage_pct=require_finite_range(blockage_pct, "blockage_pct", 0.0, 100.0),
    )
    detail = f"drainage {drainage_id} blockage {values['blockage_pct']}%"
    return record_reading(store, _SPEC, drainage_id, values, actor, detail)


def list_drainage(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("drainage_assets", bridge_id)


def transition_drainage(
    store: Store, *, actor: str, drainage_id: int, status: str
) -> dict[str, Any]:
    """Retire a drainage asset as replaced or removed; no return.

    A retired gully or pipe leaves the design-storm attention list
    and stops accepting blockage readings; its replacement carries
    its own catchment and capacity figures.
    """
    return transition_register(store, _SPEC, drainage_id, actor, status)


def design_flow_l_s(catchment_m2: float, runoff_coefficient: float) -> float:
    """Rational-method peak flow for the design storm, litres/second.

    Q = C * i * A with i in mm/h and A in m2 gives litres per hour
    directly (1 mm over 1 m2 is 1 litre); divide by 3600 for l/s.
    """
    return round(runoff_coefficient * DESIGN_STORM_MM_H * catchment_m2 / 3600.0, 3)


def _assess(asset: dict[str, Any], blockage_pct: float | None) -> dict[str, Any]:
    design = design_flow_l_s(float(asset["catchment_m2"]), float(asset["runoff_coefficient"]))
    blockage = blockage_pct or 0.0
    effective = round(float(asset["capacity_l_s"]) * (1.0 - blockage / 100.0), 3)
    state = first_failure_state(
        (blockage >= BLOCKAGE_ALERT_PCT, "blocked"),
        (effective < design, "undersized"),
        (effective < design * 1.25, "marginal"),
        ok_state="adequate",
    )
    return {
        "drainage_id": asset["id"],
        "bridge_id": asset["bridge_id"],
        "code": asset["code"],
        "kind": asset["kind"],
        "state": state,
        "design_flow_l_s": design,
        "capacity_l_s": asset["capacity_l_s"],
        "blockage_pct": blockage_pct,
        "effective_capacity_l_s": effective,
        "headroom_l_s": round(effective - design, 3),
    }


def drainage_assessment(store: Store, drainage_id: int) -> dict[str, Any]:
    asset = store.require_row("drainage_assets", drainage_id)
    latest = store.fetch_one(
        "SELECT blockage_pct FROM drainage_readings WHERE drainage_id = ? "
        "ORDER BY measured_on DESC, id DESC LIMIT 1",
        (drainage_id,),
    )
    pct = float(latest["blockage_pct"]) if latest is not None else None
    return _assess(asset, pct)


def drainage_attention(store: Store) -> dict[str, Any]:
    """Assets that cannot pass the design storm as they stand.

    One query fetches every in-service asset with its latest
    blockage reading; the capacity arithmetic runs over those rows.
    """
    rows = store.rows_with_latest(
        "drainage_assets", "drainage_readings", "drainage_id", "blockage_pct"
    )
    assessed = []
    for row in rows:
        latest = row.pop("latest_value")
        assessed.append(_assess(row, float(latest) if latest is not None else None))
    attention = [row for row in assessed if row["state"] in ("blocked", "undersized")]
    attention.sort(key=lambda row: (float(row["headroom_l_s"]), int(row["drainage_id"])))
    return {
        "assets_checked": len(assessed),
        "needing_attention": len(attention),
        "items": attention,
    }


# Grate inlet discharge coefficient and the ponding depth a
# traffic lane tolerates before spray and aquaplaning govern.
GRATE_DISCHARGE_COEFFICIENT = 0.6
PONDING_ALERT_MM = 10.0


def orifice_flow_l_s(*, area_m2: float, head_mm: float, discharge_coefficient: float) -> float:
    """Flow through an opening under a ponding head, litres/second.

    Orifice behaviour: flow grows with the square root of
    head. Shared by grate capacity and membrane leakage so a
    hole in the deck and a grate in it obey one physics.
    """
    area = require_finite_range(area_m2, "area_m2", 0.0, 5.0)
    head = require_finite_range(head_mm, "head_mm", 0.0, 500.0)
    coefficient = require_finite_range(discharge_coefficient, "discharge_coefficient", 0.1, 1.0)
    velocity = math.sqrt(2.0 * GRAVITY_M_S2 * head / 1000.0)
    return round(coefficient * area * velocity * 1000.0, 6)


def grate_capacity_l_s(*, grate_area_m2: float, ponding_depth_mm: float) -> float:
    """Flow a deck grate passes under the stated ponding depth.

    A grate that only works under deep ponding is a grate that
    floods the lane first and drains it second.
    """
    require_positive(grate_area_m2, "grate_area_m2", max_value=5.0)
    return round(
        orifice_flow_l_s(
            area_m2=grate_area_m2,
            head_mm=ponding_depth_mm,
            discharge_coefficient=GRATE_DISCHARGE_COEFFICIENT,
        ),
        3,
    )


def ponding_depth_mm(*, flow_l_s: float, grate_area_m2: float) -> float:
    """Ponding depth a grate needs to pass the stated flow.

    The inverse question, and the one that matters on a deck:
    given the design flow, how deep does water stand in the
    lane before the grate keeps up?
    """
    flow = require_positive(flow_l_s, "flow_l_s", max_value=10_000.0)
    area = require_positive(grate_area_m2, "grate_area_m2", max_value=5.0)
    velocity = flow / 1000.0 / (GRATE_DISCHARGE_COEFFICIENT * area)
    return round(velocity**2 / (2.0 * GRAVITY_M_S2) * 1000.0, 2)


def runoff_flow_l_s(
    *,
    rainfall_mm_per_hour: float,
    catchment_area_m2: float,
    runoff_coefficient: float = 0.95,
) -> float:
    """Design runoff from a deck catchment in a stated storm.

    A sealed deck sheds almost everything that falls on it;
    the coefficient near one is why bridge drainage is sized
    on rainfall directly, not on what the ground absorbs.
    """
    rainfall = require_finite_range(rainfall_mm_per_hour, "rainfall_mm_per_hour", 0.0, 500.0)
    area = require_positive(catchment_area_m2, "catchment_area_m2", max_value=1_000_000.0)
    coefficient = require_finite_range(runoff_coefficient, "runoff_coefficient", 0.0, 1.0)
    return round(coefficient * rainfall * area / 3600.0, 2)


def scupper_spacing_assessment(
    *,
    deck_length_m: float,
    deck_width_m: float,
    rainfall_mm_per_hour: float,
    scupper_capacity_l_s: float,
    scupper_count: int,
) -> dict[str, Any]:
    """Screen scupper count against design storm runoff.

    Too few scuppers and the storm ponds in the lane; the
    spacing that results is reported because maintenance
    clears scuppers by location, not by arithmetic.
    """
    length = require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
    capacity_each = require_positive(
        scupper_capacity_l_s, "scupper_capacity_l_s", max_value=1_000.0
    )
    if scupper_count < 1 or scupper_count > 10_000:
        raise ValidationError("scupper_count must be between 1 and 10000")
    runoff = runoff_flow_l_s(
        rainfall_mm_per_hour=rainfall_mm_per_hour, catchment_area_m2=length * width
    )
    total_capacity = capacity_each * scupper_count
    state = utilisation_state(runoff / total_capacity, over_state="scuppers_undersized")
    return {
        "runoff_l_s": runoff,
        "total_capacity_l_s": round(total_capacity, 2),
        "spacing_m": round(length / scupper_count, 2),
        "state": state,
    }
