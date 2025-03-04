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
    DAYS_PER_YEAR,
    first_failure_state,
    parse_date,
    require_choice,
    require_finite_range,
    require_positive,
)

SUPPORT_TYPES = ("pier", "abutment", "pile_cap", "spread_footing", "retaining_wall")
# Settlement still moving faster than this a year after handover
# has not finished consolidating and earns a geotechnical look.
RAPID_RATE_MM_YEAR = 5.0
# Angular distortion limits as 1-in-N: beyond 1 in 500 starts
# cracking approach slabs and binding bearings; 1 in 150 is
# where structural distress, not finishes, is the concern.
DISTORTION_SERVICEABILITY = 500.0
DISTORTION_STRUCTURAL = 150.0
DISTORTION_LIMIT = 1.0 / DISTORTION_SERVICEABILITY
# Tilt beyond this on a support face suggests rotation, not just
# vertical settlement, and changes the remedy entirely.
TILT_ALERT_MM_PER_M = 2.0
_SPEC = RegisterSpec(
    "settlement_points", "settlement_readings", "settlement point", "settlement_point"
)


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
        support,
        installed_on,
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
        place_key="support",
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
    return record_reading(store, _SPEC, point_id, values, actor, detail)


def list_points(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("settlement_points", bridge_id)


def transition_point(store: Store, *, actor: str, point_id: int, status: str) -> dict[str, Any]:
    """Retire a monitoring point as replaced or removed; no return.

    A replaced stud starts a new baseline, so its levelling history
    must not be spliced onto the point it replaced.
    """
    return transition_register(store, _SPEC, point_id, actor, status)


_LATEST_LEVELLING_SQL = """
SELECT p.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.elevation_m AS elevation_m,
       r.tilt_mm_per_m AS tilt_mm_per_m,
       f.measured_on AS first_on, f.elevation_m AS first_elevation_m
FROM settlement_points p
JOIN bridges b ON b.id = p.bridge_id
LEFT JOIN settlement_readings r ON r.id = (
    SELECT r2.id FROM settlement_readings r2
    WHERE r2.point_id = p.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
LEFT JOIN settlement_readings f ON f.id = (
    SELECT f2.id FROM settlement_readings f2
    WHERE f2.point_id = p.id
    ORDER BY f2.measured_on ASC, f2.id ASC LIMIT 1
)
WHERE p.status = 'in_service' AND (? IS NULL OR p.id = ?)
ORDER BY b.code, p.code
"""


def _assess(row: dict[str, Any]) -> dict[str, Any]:
    baseline = float(row["baseline_elevation_m"])
    allowable = float(row["allowable_settlement_mm"])
    span_m = float(row["span_to_adjacent_m"])
    elevation = row["elevation_m"]
    if elevation is None:
        state = "no_reading"
        settlement_mm = None
        rate_mm_year = None
        distortion = None
        tilt = None
    else:
        settlement_mm = (baseline - float(elevation)) * 1000.0
        tilt = float(row["tilt_mm_per_m"])
        one_in_n = angular_distortion(
            differential_settlement_mm=settlement_mm, span_to_adjacent_m=span_m
        )["one_in_n"]
        distortion = 1.0 / float(one_in_n) if one_in_n is not None else 0.0
        first_on = parse_date(str(row["first_on"]), "measured_on")
        latest_on = parse_date(str(row["reading_on"]), "measured_on")
        years = (latest_on - first_on).days / DAYS_PER_YEAR
        if years > 0:
            moved_mm = (float(row["first_elevation_m"]) - float(elevation)) * 1000.0
            rate_mm_year = moved_mm / years
        else:
            rate_mm_year = None
        if settlement_mm > allowable:
            state = "allowable_exceeded"
        elif distortion > DISTORTION_LIMIT:
            state = "distortion_alert"
        elif rate_mm_year is not None and rate_mm_year > RAPID_RATE_MM_YEAR:
            state = "rapid_settlement"
        elif abs(tilt) > TILT_ALERT_MM_PER_M:
            state = "tilting"
        elif settlement_mm < -10.0:
            state = "heaving"
        else:
            state = "stable"
    assessed = assessed_identity(row, "point_id", "support_type")
    assessed.update(
        {
            "support": row["support"],
            "baseline_elevation_m": baseline,
            "allowable_settlement_mm": allowable,
            "latest_elevation_m": float(elevation) if elevation is not None else None,
            "settlement_mm": round(settlement_mm, 1) if settlement_mm is not None else None,
            "rate_mm_per_year": round(rate_mm_year, 2) if rate_mm_year is not None else None,
            "angular_distortion": round(distortion, 5) if distortion is not None else None,
            "tilt_mm_per_m": tilt,
            "state": state,
        }
    )
    return assessed


def point_assessment(store: Store, point_id: int) -> dict[str, Any]:
    row = in_service_row(
        store, "settlement_points", point_id, _LATEST_LEVELLING_SQL, "settlement point"
    )
    return _assess(row)


def settlement_attention(store: Store) -> dict[str, Any]:
    """Points moving beyond their limits, largest settlement first."""
    rows = store.fetch_all(_LATEST_LEVELLING_SQL, (None, None))
    assessed = [_assess(row) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("stable", "no_reading")]
    urgent.sort(key=lambda row: (-abs(float(row["settlement_mm"] or 0.0)), int(row["point_id"])))
    return attention_summary("points_checked", assessed, urgent)


def angular_distortion(
    *,
    differential_settlement_mm: float,
    span_to_adjacent_m: float,
) -> dict[str, Any]:
    """Distortion between adjacent supports as a 1-in-N slope.

    Total settlement rarely damages a bridge; differential
    settlement twists it. Expressing the difference over the
    span as 1-in-N puts it on the scale engineers already
    judge building damage by.
    """
    differential = require_finite_range(
        differential_settlement_mm, "differential_settlement_mm", -5_000.0, 5_000.0
    )
    span = require_positive(span_to_adjacent_m, "span_to_adjacent_m", max_value=2_000.0)
    if differential == 0:
        return {"differential_mm": 0.0, "one_in_n": None, "state": "level"}
    one_in_n = span * 1000.0 / abs(differential)
    state = first_failure_state(
        (one_in_n < DISTORTION_STRUCTURAL, "structural_distress"),
        (one_in_n < DISTORTION_SERVICEABILITY, "serviceability_damage"),
    )
    return {
        "differential_mm": differential,
        "span_to_adjacent_m": span,
        "one_in_n": round(one_in_n, 1),
        "state": state,
    }
