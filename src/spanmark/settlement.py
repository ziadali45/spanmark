"""Foundation settlement monitoring: levelling points on supports.

A pier that sinks evenly is mostly a ride-quality problem; a pier
that sinks faster than its neighbour twists the deck and redistributes
load into bearings and joints that never asked for it. Each point
therefore carries its baseline elevation from handover, the
settlement the designer allowed, and the span to the adjacent
support, so a levelling reading can be judged as total movement,
rate of movement, and angular distortion across the span.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
    require_text,
)

SUPPORT_TYPES = ("pier", "abutment", "pile_cap", "spread_footing", "retaining_wall")
# Settlement still moving faster than this a year after handover
# has not finished consolidating and earns a geotechnical look.
RAPID_RATE_MM_YEAR = 5.0
# Angular distortion beyond 1 in 500 starts cracking approach
# slabs and binding bearings on most deck types.
DISTORTION_LIMIT = 1.0 / 500.0
# Tilt beyond this on a support face suggests rotation, not just
# vertical settlement, and changes the remedy entirely.
TILT_ALERT_MM_PER_M = 2.0


def register_point(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    support: str,
    support_type: str,
    baseline_elevation_m: float,
    allowable_settlement_mm: float,
    span_to_adjacent_m: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        support=require_text(support, "support"),
        support_type=require_choice(support_type, "support_type", SUPPORT_TYPES),
        baseline_elevation_m=require_finite_range(
            baseline_elevation_m, "baseline_elevation_m", -100.0, 5000.0
        ),
        allowable_settlement_mm=require_positive(
            allowable_settlement_mm, "allowable_settlement_mm", max_value=1000.0
        ),
        span_to_adjacent_m=require_positive(
            span_to_adjacent_m, "span_to_adjacent_m", max_value=2000.0
        ),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "settlement_points", values, actor, "settlement_point", label="settlement point"
    )


def record_levelling(
    store: Store,
    *,
    actor: str,
    point_id: int,
    measured_on: str,
    elevation_m: float,
    tilt_mm_per_m: float,
    measured_by: str,
) -> dict[str, Any]:
    elevation = require_finite_range(elevation_m, "elevation_m", -100.0, 5000.0)
    tilt = require_finite_range(tilt_mm_per_m, "tilt_mm_per_m", -50.0, 50.0)
    values = reading_values(
        "point_id",
        point_id,
        measured_on,
        measured_by,
        elevation_m=elevation,
        tilt_mm_per_m=tilt,
    )
    detail = f"settlement point {point_id} levelled at {elevation:g} m"
    return store.create_reading(
        "settlement_points",
        point_id,
        "settlement point",
        "settlement_readings",
        values,
        actor,
        "settlement_point",
        detail,
        "reading",
    )


def list_points(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("settlement_points", bridge_id)


def transition_point(store: Store, *, actor: str, point_id: int, status: str) -> dict[str, Any]:
    """Retire a monitoring point as replaced or removed; no return.

    A replaced stud starts a new baseline, so its levelling history
    must not be spliced onto the point it replaced.
    """
    return transition_component(
        store, "settlement_points", point_id, actor, status, "settlement_point"
    )
