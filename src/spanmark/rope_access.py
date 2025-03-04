"""Rope access anchors for inspection under the deck.

Inspectors descend on ropes where platforms cannot
reach; anchors must hold working and backup lines
independently, and the rope angle at the edge decides
how much of the load becomes a sideways pull on the
parapet. Screening anchor capacity, edge angle, and
rescue provision names whether the descent is a system
or a hope.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    bend_resultant,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Anchor capacity floor per line for rope access work,
# kilonewtons, before any sharing is credited.
ANCHOR_CAPACITY_MIN_KN = 15.0


def edge_load_kn(*, climber_load_kn: float, rope_angle_deg: float) -> float:
    """Resultant load where the rope bends over the edge.

    A shallow angle multiplies tension into the edge
    protection and parapet; padding spreads abrasion
    but does nothing for the force itself.
    """
    load = require_positive(climber_load_kn, "climber_load_kn", max_value=10.0)
    angle = require_finite_range(rope_angle_deg, "rope_angle_deg", 0.0, 180.0)
    return round(bend_resultant(load, angle), 4)


def rope_access_assessment(
    *,
    climber_load_kn: float,
    rope_angle_deg: float,
    working_anchor_kn: float,
    backup_anchor_kn: float,
    edge_capacity_kn: float,
    rescue_minutes: float,
    rescue_limit_minutes: float,
) -> dict[str, Any]:
    """Screen anchors, edge load, and rescue time."""
    working = require_positive(working_anchor_kn, "working_anchor_kn", max_value=1_000.0)
    backup = require_positive(backup_anchor_kn, "backup_anchor_kn", max_value=1_000.0)
    edge = require_positive(edge_capacity_kn, "edge_capacity_kn", max_value=1_000.0)
    rescue = require_finite_range(rescue_minutes, "rescue_minutes", 0.0, 1_440.0)
    limit = require_positive(rescue_limit_minutes, "rescue_limit_minutes", max_value=1_440.0)
    load = edge_load_kn(climber_load_kn=climber_load_kn, rope_angle_deg=rope_angle_deg)
    state = first_failure_state(
        (working < ANCHOR_CAPACITY_MIN_KN, "working_anchor_weak"),
        (backup < ANCHOR_CAPACITY_MIN_KN, "backup_anchor_weak"),
        (load > edge, "edge_load_exceeded"),
        (rescue > limit, "rescue_time_excessive"),
        ok_state="acceptable",
    )
    return {"edge_load_kn": load, "state": state}


def clearance_assessment(
    *,
    rope_length_m: float,
    rope_stretch_share: float,
    fall_distance_m: float,
    clearance_below_m: float,
    swing_radius_m: float,
    obstruction_distance_m: float,
) -> dict[str, Any]:
    """Screen fall clearance and swing under a bridge deck.

    A fall arrested late still strikes water or steel
    below: rope stretch, harness elongation, and body
    height consume clearance, and pendulum swing carries
    the climber into piers the vertical drop misses.
    """
    length = require_positive(rope_length_m, "rope_length_m", max_value=1_000.0)
    stretch = require_finite_range(rope_stretch_share, "rope_stretch_share", 0.0, 0.5)
    fall = require_finite_range(fall_distance_m, "fall_distance_m", 0.0, 100.0)
    clearance = require_positive(clearance_below_m, "clearance_below_m", max_value=1_000.0)
    swing = require_finite_range(swing_radius_m, "swing_radius_m", 0.0, 1_000.0)
    obstruction = require_positive(
        obstruction_distance_m, "obstruction_distance_m", max_value=1_000.0
    )
    required = fall + length * stretch + 1.8
    state = first_failure_state(
        (required > clearance, "clearance_insufficient"),
        (swing > obstruction, "swing_strike_expected"),
        (required / clearance > 0.85, "clearance_margin_low"),
        ok_state="acceptable",
    )
    return {"required_clearance_m": round(required, 4), "state": state}
