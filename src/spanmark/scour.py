"""Scour monitoring at piers: depth readings and trend alerts.

Scour depth is measured below the reference bed level. A pier whose
latest reading crosses the alert depth, or is deepening fast between
readings, is flagged for the underwater inspection programme.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.hydraulics import froude_number
from spanmark.store import Store
from spanmark.validation import (
    DAYS_PER_YEAR,
    GRAVITY_M_S2,
    first_failure_state,
    lookup_table_value,
    parse_date,
    require_choice,
    require_finite_range,
    require_percent,
    require_positive,
    require_text,
    state_result,
    verdict_result,
)

SCOUR_METHODS = ("diver", "sonar", "rod", "survey")
ALERT_DEPTH_M = 2.0
RAPID_DEEPENING_M_PER_YEAR = 0.5


def record_reading(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    pier_ref: str,
    measured_on: str,
    depth_m: float,
    method: str,
) -> dict[str, Any]:
    depth = require_finite_range(depth_m, "depth_m", 0.0, 50.0)
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "pier_ref": require_text(pier_ref, "pier_ref", max_length=40),
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "depth_m": depth,
        "method": require_choice(method, "method", SCOUR_METHODS),
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        detail = f"{depth} m"
        return store.create_row("scour_readings", values, actor, "scour_reading", detail, "measure")


def pier_trend(store: Store, bridge_id: int, pier_ref: str) -> dict[str, Any]:
    store.require_row("bridges", bridge_id)
    rows = store.fetch_all(
        "SELECT * FROM scour_readings WHERE bridge_id = ? AND pier_ref = ? "
        "ORDER BY measured_on, id",
        (bridge_id, pier_ref),
    )
    if not rows:
        return state_result("no_scour_readings", bridge_id=bridge_id, pier_ref=pier_ref, readings=0)
    latest = rows[-1]
    result: dict[str, Any] = {
        "bridge_id": bridge_id,
        "pier_ref": pier_ref,
        "readings": len(rows),
        "latest_depth_m": latest["depth_m"],
        "latest_on": latest["measured_on"],
        "alert": float(latest["depth_m"]) >= ALERT_DEPTH_M,
    }
    if len(rows) >= 2:
        first = rows[0]
        years = (
            parse_date(str(latest["measured_on"]), "measured_on")
            - parse_date(str(first["measured_on"]), "measured_on")
        ).days / DAYS_PER_YEAR
        if years > 0:
            rate = (float(latest["depth_m"]) - float(first["depth_m"])) / years
            result["deepening_m_per_year"] = round(rate, 3)
            result["rapid"] = rate >= RAPID_DEEPENING_M_PER_YEAR
    return result


def scour_alerts(store: Store) -> list[dict[str, Any]]:
    """Piers whose latest reading is at or beyond the alert depth."""
    return store.fetch_all(
        """
        SELECT r.bridge_id, b.code AS bridge_code, r.pier_ref,
               r.depth_m, r.measured_on
        FROM scour_readings r JOIN bridges b ON b.id = r.bridge_id
        WHERE r.depth_m >= ?
          AND r.id = (
              SELECT r2.id FROM scour_readings r2
              WHERE r2.bridge_id = r.bridge_id AND r2.pier_ref = r.pier_ref
              ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
          )
        ORDER BY r.depth_m DESC, b.code
        """,
        (ALERT_DEPTH_M,),
    )


def list_readings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.rows("scour_readings", "pier_ref, measured_on, id", "bridge_id = ?", (bridge_id,))


# Riprap stability: stone size from the Isbash relation with a
# turbulence factor for flow around a pier, and rock density
# ratio against water.
RIPRAP_TURBULENCE_FACTOR = 1.5
ROCK_SPECIFIC_GRAVITY = 2.65


def riprap_stone_size_m(*, velocity_m_s: float) -> float:
    """Median stone size that resists the stated flow velocity.

    Isbash: diameter grows with velocity squared, so a flood
    twice as fast needs stone four times the diameter and
    sixty-four times the weight. Undersized riprap does not
    degrade gracefully; it leaves.
    """
    velocity = require_finite_range(velocity_m_s, "velocity_m_s", 0.0, 15.0)
    denominator = 2.0 * GRAVITY_M_S2 * (ROCK_SPECIFIC_GRAVITY - 1.0)
    return round(RIPRAP_TURBULENCE_FACTOR**2 * velocity**2 / denominator, 3)


def riprap_layer_thickness_m(*, velocity_m_s: float) -> float:
    """Layer thickness for the sized stone, two diameters minimum.

    A single stone thick is a suggestion; two diameters let
    stones interlock and still cover the bed when one shifts.
    """
    return round(2.0 * riprap_stone_size_m(velocity_m_s=velocity_m_s), 3)


def critical_velocity_m_s(*, stone_size_m: float) -> float:
    """Flow velocity that starts moving stone of the stated size."""
    size = require_positive(stone_size_m, "stone_size_m", max_value=5.0)
    numerator = 2.0 * GRAVITY_M_S2 * (ROCK_SPECIFIC_GRAVITY - 1.0) * size
    return round(math.sqrt(numerator) / RIPRAP_TURBULENCE_FACTOR, 3)


def pier_scour_depth_m(
    *,
    pier_width_m: float,
    flow_depth_m: float,
    velocity_m_s: float,
    shape_factor: float = 1.0,
) -> float:
    """Local pier scour depth, CSU equation screening form.

    Scour grows with pier width and the square root of depth,
    driven by the Froude number; it is the hole the flood
    digs at the pier nose while nobody can see the bed.
    """
    width = require_positive(pier_width_m, "pier_width_m", max_value=50.0)
    depth = require_positive(flow_depth_m, "flow_depth_m", max_value=100.0)
    velocity = require_finite_range(velocity_m_s, "velocity_m_s", 0.0, 30.0)
    shape = require_finite_range(shape_factor, "shape_factor", 0.8, 1.1)
    froude = froude_number(velocity, depth)
    depth_scour = 2.0 * shape * width**0.65 * depth**0.35 * froude**0.43
    return round(float(depth_scour), 3)


def foundation_scour_assessment(
    *,
    pier_width_m: float,
    flow_depth_m: float,
    velocity_m_s: float,
    foundation_depth_m: float,
) -> dict[str, Any]:
    """Screen predicted scour against foundation embedment.

    The question is not how deep the hole gets but whether
    anything is left holding the pier when it does; margin
    under a metre of embedment is a scour-critical bridge.
    """
    foundation = require_positive(foundation_depth_m, "foundation_depth_m", max_value=100.0)
    scour = pier_scour_depth_m(
        pier_width_m=pier_width_m, flow_depth_m=flow_depth_m, velocity_m_s=velocity_m_s
    )
    margin = foundation - scour
    state = first_failure_state(
        (margin < 0, "foundation_undermined"),
        (margin < 1.0, "scour_critical"),
        (margin < 2.0, "margin_low"),
    )
    return state_result(
        state,
        predicted_scour_m=scour,
        foundation_depth_m=foundation,
        embedment_margin_m=round(margin, 3),
    )


# Apron extent beyond the pier nose, as a multiple of pier
# width, by countermeasure type: a launching apron must
# reach far enough to fall into the hole it prevents.
APRON_EXTENT_FACTOR = {
    "launching_apron": 2.0,
    "flat_apron": 1.5,
    "grouted_riprap": 1.2,
    "concrete_mattress": 1.0,
}
# Stone loss share beyond which the layer no longer
# interlocks and the bed is exposed between stones.
STONE_LOSS_ALERT_PCT = 25.0


def riprap_apron_assessment(
    *,
    countermeasure_type: str,
    pier_width_m: float,
    apron_extent_m: float,
    placed_stone_size_m: float,
    design_velocity_m_s: float,
    stone_loss_pct: float,
    layer_thickness_m: float,
) -> dict[str, Any]:
    """Placed riprap apron against stone size, extent, and loss.

    Riprap fails three ways: stone too small for the flood,
    apron too short to launch into the scour hole, and stone
    already gone so the layer is a rumour. Each is judged
    against the placed work, not the drawing.
    """
    factor, known = lookup_table_value(APRON_EXTENT_FACTOR, countermeasure_type, "flat_apron")
    width = require_positive(pier_width_m, "pier_width_m", max_value=50.0)
    extent = require_finite_range(apron_extent_m, "apron_extent_m", 0.0, 500.0)
    placed = require_positive(placed_stone_size_m, "placed_stone_size_m", max_value=5.0)
    velocity = require_finite_range(design_velocity_m_s, "design_velocity_m_s", 0.0, 15.0)
    loss = require_percent(stone_loss_pct, "stone_loss_pct")
    thickness = require_finite_range(layer_thickness_m, "layer_thickness_m", 0.0, 10.0)
    required_stone = riprap_stone_size_m(velocity_m_s=velocity)
    required_extent = factor * width
    required_thickness = riprap_layer_thickness_m(velocity_m_s=velocity)
    effective_thickness = thickness * (1.0 - loss / 100.0)
    state = first_failure_state(
        (not known, "countermeasure_unknown_flat_apron_assumed"),
        (placed < required_stone, "stone_undersized_for_flood"),
        (extent < required_extent, "apron_too_short_to_launch"),
        (loss >= STONE_LOSS_ALERT_PCT, "stone_loss_exposes_bed"),
        (effective_thickness < required_thickness, "layer_too_thin_after_loss"),
        ok_state="apron_countermeasure_sound",
    )
    return state_result(
        state,
        countermeasure_type=countermeasure_type,
        required_stone_size_m=required_stone,
        required_extent_m=round(required_extent, 2),
        required_thickness_m=required_thickness,
        effective_thickness_m=round(effective_thickness, 3),
        stone_loss_pct=loss,
    )


# Effective pier width multiplier from a debris raft, by
# raft kind: floating trash mats widen the pier a little,
# a lodged tree with root plate widens it like a second
# pier, and a full log jam is a dam with a bridge in it.
DEBRIS_RAFT_WIDTH_FACTOR = {
    "trash_mat": 1.2,
    "branch_raft": 1.6,
    "lodged_tree": 2.2,
    "log_jam": 3.0,
}
# Blockage share of the waterway beyond which afflux,
# not local scour, becomes the flood problem.
WATERWAY_BLOCKAGE_ALERT = 0.25


def debris_raft_scour_assessment(
    *,
    raft_kind: str,
    pier_width_m: float,
    flow_depth_m: float,
    velocity_m_s: float,
    clear_water_scour_m: float,
    foundation_depth_m: float,
    waterway_width_m: float,
) -> dict[str, Any]:
    """Screen scour deepened by a debris raft on a pier.

    Debris does not scour; it widens the pier the river
    sees, and scour depth follows effective width. A
    raft that doubles the width deepens the hole toward
    the foundation while also blocking the waterway and
    raising afflux upstream. Removal urgency is stated
    against foundation depth, because a raft on a deep
    foundation is housekeeping and the same raft on a
    shallow one is an emergency.
    """
    factor, known = lookup_table_value(DEBRIS_RAFT_WIDTH_FACTOR, raft_kind, "log_jam")
    pier = require_positive(pier_width_m, "pier_width_m", max_value=100.0)
    depth = require_positive(flow_depth_m, "flow_depth_m", max_value=200.0)
    velocity = require_positive(velocity_m_s, "velocity_m_s", max_value=30.0)
    clear = require_finite_range(clear_water_scour_m, "clear_water_scour_m", 0.0, 100.0)
    foundation = require_positive(foundation_depth_m, "foundation_depth_m", max_value=200.0)
    waterway = require_positive(waterway_width_m, "waterway_width_m", max_value=10_000.0)
    effective_width = pier * factor
    raft_scour = clear * factor**0.65
    blockage = effective_width / waterway
    froude = velocity / math.sqrt(GRAVITY_M_S2 * depth)
    return verdict_result(
        (not known, "raft_kind_unknown_log_jam_assumed"),
        (raft_scour >= foundation, "raft_scour_reaches_foundation"),
        (blockage > WATERWAY_BLOCKAGE_ALERT, "waterway_blockage_afflux_risk"),
        (raft_scour > 0.8 * foundation, "remove_raft_before_next_flood"),
        (froude > 0.8, "near_critical_flow_debris_mobile"),
        ok_state="raft_scour_tolerable_monitor",
        raft_kind=raft_kind,
        effective_pier_width_m=round(effective_width, 3),
        raft_scour_m=round(raft_scour, 3),
        foundation_margin_m=round(foundation - raft_scour, 3),
        waterway_blockage_share=round(blockage, 4),
        froude_number=round(froude, 4),
    )
