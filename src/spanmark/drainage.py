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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    GRAVITY_M_S2,
    lookup_table_value,
    require_count,
    require_deck_width_m,
    require_finite_range,
    require_percent,
    require_positive,
    require_share,
    state_result,
    utilisation_state,
    verdict_result,
)

DRAINAGE_KINDS = ("gully", "scupper", "carrier_pipe", "channel", "outfall")
# Design storm intensity for the capacity check, mm per hour. A
# 1-in-10-year short-duration storm for temperate lowland roads.
DESIGN_STORM_MM_H = 50.0
BLOCKAGE_ALERT_PCT = 40.0
_SPEC = registers.RegisterSpec("drainage_assets", "drainage_readings", "drainage asset")


register_drainage = registers.component_register(
    _SPEC,
    (
        ("kind", registers.choice_field(DRAINAGE_KINDS)),
        ("catchment_m2", registers.positive_field(1_000_000.0)),
        ("runoff_coefficient", registers.finite_field(0.05, 1.0)),
        ("capacity_l_s", registers.positive_field(1_000_000.0)),
    ),
    label="drainage",
)

record_blockage = registers.reading_recorder(
    _SPEC,
    "drainage_id",
    (("blockage_pct", registers.percent_field()),),
    lambda did, values: f"drainage {did} blockage {values['blockage_pct']}%",
)


# A retired gully leaves the design-storm attention list; its
# replacement carries its own catchment and capacity figures.
list_drainage, transition_drainage = registers.list_and_transition(_SPEC, "drainage_id")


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
    return verdict_result(
        (blockage >= BLOCKAGE_ALERT_PCT, "blocked"),
        (effective < design, "undersized"),
        (effective < design * 1.25, "marginal"),
        ok_state="adequate",
        drainage_id=asset["id"],
        bridge_id=asset["bridge_id"],
        code=asset["code"],
        kind=asset["kind"],
        design_flow_l_s=design,
        capacity_l_s=asset["capacity_l_s"],
        blockage_pct=blockage_pct,
        effective_capacity_l_s=effective,
        headroom_l_s=round(effective - design, 3),
    )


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
    return state_result(
        "drainage_attention_needed" if attention else "drainage_passes_design_storm",
        assets_checked=len(assessed),
        needing_attention=len(attention),
        items=attention,
    )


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
    coefficient = require_share(runoff_coefficient, "runoff_coefficient")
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
    width = require_deck_width_m(deck_width_m)
    capacity_each = require_positive(
        scupper_capacity_l_s, "scupper_capacity_l_s", max_value=1_000.0
    )
    scuppers = require_count(scupper_count, "scupper_count", max_count=10_000)
    runoff = runoff_flow_l_s(
        rainfall_mm_per_hour=rainfall_mm_per_hour, catchment_area_m2=length * width
    )
    total_capacity = capacity_each * scuppers
    state = utilisation_state(runoff / total_capacity, over_state="scuppers_undersized")
    return state_result(
        state,
        runoff_l_s=runoff,
        total_capacity_l_s=round(total_capacity, 2),
        spacing_m=round(length / scuppers, 2),
    )


# Manning roughness by carrier pipe material: smooth plastic
# against corroded iron is a capacity decision, not a detail.
PIPE_ROUGHNESS = {
    "pvc": 0.009,
    "hdpe": 0.010,
    "concrete": 0.013,
    "cast_iron": 0.014,
    "corroded_iron": 0.020,
}
# Flow velocity above which grit scours the pipe invert, m/s.
SCOUR_VELOCITY_M_S = 3.0
# Velocity below which silt settles instead of flushing, m/s.
SELF_CLEANSING_M_S = 0.75


def carrier_pipe_assessment(
    *,
    pipe_material: str,
    diameter_mm: float,
    gradient_pct: float,
    blockage_pct: float,
    design_flow_l_s: float,
) -> dict[str, Any]:
    """Carrier pipe capacity by Manning, discounted for blockage.

    Scuppers collect the storm; the carrier pipe decides
    whether it leaves. Full-bore Manning capacity falls with
    roughness and rises with gradient, and measured blockage
    takes its share of the bore before the design flow is
    judged. Velocity is reported both ways: too slow silts,
    too fast scours.
    """
    roughness, known = lookup_table_value(PIPE_ROUGHNESS, pipe_material, "cast_iron")
    diameter = require_positive(diameter_mm, "diameter_mm", max_value=5_000.0) / 1000.0
    gradient = require_percent(gradient_pct, "gradient_pct") / 100.0
    blockage = require_percent(blockage_pct, "blockage_pct")
    design_flow = require_positive(design_flow_l_s, "design_flow_l_s", max_value=100_000.0)
    area = math.pi * diameter**2 / 4.0
    hydraulic_radius = diameter / 4.0
    velocity = (1.0 / roughness) * hydraulic_radius ** (2.0 / 3.0) * math.sqrt(gradient)
    full_capacity = velocity * area * 1000.0
    clear_capacity = full_capacity * (1.0 - blockage / 100.0)
    utilisation = design_flow / clear_capacity if clear_capacity > 0 else 999.0
    return verdict_result(
        (not known, "pipe_material_unknown_cast_iron_assumed"),
        (blockage >= BLOCKAGE_ALERT_PCT, "carrier_pipe_blocked_clean_first"),
        (utilisation > 1.0, "carrier_pipe_undersized"),
        (velocity > SCOUR_VELOCITY_M_S, "invert_scour_velocity"),
        (velocity < SELF_CLEANSING_M_S, "silting_velocity"),
        ok_state="carrier_pipe_adequate",
        pipe_material=pipe_material,
        velocity_m_s=round(velocity, 3),
        full_capacity_l_s=round(full_capacity, 2),
        clear_capacity_l_s=round(clear_capacity, 2),
        utilisation=round(utilisation, 3),
    )


# Runoff coefficient by deck surface: open-graded asphalt
# drinks the first rain, polished concrete sheds it all
# toward the gully line at once.
SURFACE_RUNOFF = {
    "open_graded_asphalt": 0.55,
    "dense_asphalt": 0.85,
    "concrete": 0.95,
    "steel_plate": 1.0,
}
# Ponding spread beyond this share of lane width puts
# standing water where tyres, not kerbs, must cross it.
PONDING_SPREAD_SHARE_LIMIT = 0.5


def ponding_spread_assessment(
    *,
    deck_surface: str,
    rainfall_mm_per_hour: float,
    deck_width_m: float,
    crossfall_pct: float,
    gully_spacing_m: float,
    gully_capacity_litres_s: float,
    blockage_pct: float,
) -> dict[str, Any]:
    """Screen ponding spread between gullies on a deck.

    Crossfall is the deck's first drain: too flat and
    water spreads across the lane before it finds a
    gully, too steep and the gully line takes the whole
    catchment as a river. Flow per gully is the rational
    method over its spacing; spread width is stated
    from flow against crossfall, because the same storm
    ponds twice as wide on half the fall.
    """
    runoff, known = lookup_table_value(SURFACE_RUNOFF, deck_surface, "concrete")
    rain = require_finite_range(rainfall_mm_per_hour, "rainfall_mm_per_hour", 0.0, 500.0)
    width = require_deck_width_m(deck_width_m)
    fall = require_finite_range(crossfall_pct, "crossfall_pct", 0.0, 20.0)
    spacing = require_positive(gully_spacing_m, "gully_spacing_m", max_value=1_000.0)
    capacity = require_positive(
        gully_capacity_litres_s, "gully_capacity_litres_s", max_value=100_000.0
    )
    blockage = require_percent(blockage_pct, "blockage_pct")
    flow = rain * width * spacing * runoff / 3_600.0
    effective = capacity * (1.0 - blockage / 100.0)
    utilisation = flow / effective if effective else 0.0
    spread_m = min(width, flow / (2.0 + 4.0 * fall)) if fall > 0.0 else width
    spread_share = spread_m / width
    return verdict_result(
        (not known, "deck_surface_unknown_concrete_assumed"),
        (utilisation > 1.0, "gully_capacity_exceeded"),
        (fall < 0.5, "crossfall_too_flat_to_drain"),
        (spread_share > PONDING_SPREAD_SHARE_LIMIT, "ponding_spreads_across_lane"),
        (blockage >= BLOCKAGE_ALERT_PCT, "gully_blockage_alert"),
        ok_state="deck_drains_clear",
        deck_surface=deck_surface,
        flow_per_gully_litres_s=round(flow, 3),
        effective_capacity_litres_s=round(effective, 3),
        utilisation=round(utilisation, 4),
        ponding_spread_m=round(spread_m, 3),
        spread_share=round(spread_share, 4),
    )
