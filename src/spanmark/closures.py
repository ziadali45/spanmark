"""Road closures over a bridge: full, partial, and lane closures.

Two full closures of the same bridge may not overlap, and a full
closure may not overlap any other closure kind either -- traffic is
either stopped or it is not. Partial and lane closures may overlap
each other, since they describe different restrictions.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import (
    first_failure_state,
    optional_choice,
    parse_date,
    require_choice,
    require_finite_range,
    require_text,
    require_window,
    rows_with_state,
    state_result,
)

CLOSURE_KINDS = ("full", "partial", "lane")
CLOSURE_STATUSES = ("planned", "active", "lifted", "cancelled")
CLOSURE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "planned": ("active", "cancelled"),
    "active": ("lifted",),
    "lifted": (),
    "cancelled": (),
}


def plan_closure(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    starts_on: str,
    ends_on: str,
    reason: str,
    detour: str = "",
) -> dict[str, Any]:
    kind = require_choice(kind, "kind", CLOSURE_KINDS)
    starts, ends = require_window(starts_on, ends_on)
    detour_text = require_text(detour, "detour") if kind == "full" else detour.strip()
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": kind,
        "starts_on": starts.isoformat(),
        "ends_on": ends.isoformat(),
        "reason": require_text(reason, "reason"),
        "detour": detour_text,
        "status": "planned",
    }
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id)
        if bridge["status"] == "retired":
            raise ValidationError("cannot close a retired bridge")
        clash = store.fetch_one(
            """
            SELECT id, kind FROM closures
            WHERE bridge_id = ? AND status IN ('planned', 'active')
              AND starts_on <= ? AND ends_on >= ?
              AND (? = 'full' OR kind = 'full')
            ORDER BY id LIMIT 1
            """,
            (bridge_id, ends.isoformat(), starts.isoformat(), kind),
        )
        if clash is not None:
            raise ConflictError(f"closure overlaps existing {clash['kind']} closure {clash['id']}")
        return store.create_row("closures", values, actor, "closure", kind, "plan")


def transition_closure(store: Store, *, actor: str, closure_id: int, status: str) -> dict[str, Any]:
    require_choice(status, "status", CLOSURE_STATUSES)
    with store.transaction():
        closure = store.require_row("closures", closure_id)
        current = str(closure["status"])
        require_transition(CLOSURE_TRANSITIONS, label="closure", current=current, target=status)
        if status == "active" and closure["kind"] == "full":
            store.execute(
                "UPDATE bridges SET status = 'closed' WHERE id = ? AND status != 'retired'",
                (int(closure["bridge_id"]),),
            )
        if status == "lifted" and closure["kind"] == "full":
            store.execute(
                "UPDATE bridges SET status = 'restricted' WHERE id = ? AND status = 'closed'",
                (int(closure["bridge_id"]),),
            )
        return store.set_status("closures", closure_id, status, actor, "closure", current)


def list_closures(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    on_date: str | None = None,
) -> list[dict[str, Any]]:
    optional_choice(status, "status", CLOSURE_STATUSES)
    day = parse_date(on_date, "on_date").isoformat() if on_date else None
    return rows_with_state(
        store.fetch_all(
            """
            SELECT c.*, b.code AS bridge_code FROM closures c
            JOIN bridges b ON b.id = c.bridge_id
            WHERE (? IS NULL OR c.bridge_id = ?)
              AND (? IS NULL OR c.status = ?)
              AND (? IS NULL OR (c.starts_on <= ? AND c.ends_on >= ?))
            ORDER BY c.starts_on, c.id
            """,
            (bridge_id, bridge_id, status, status, day, day, day),
        ),
        lambda row: f"closure_{row['status']}",
    )


def closure_burden(
    *,
    full_closure_days: float,
    partial_closure_days: float,
    lane_closure_days: float,
    period_days: float,
    vehicles_per_day: float,
) -> dict[str, Any]:
    """How much of a period a bridge spent restricted.

    Counting closures flatters a bridge with many short
    lane closures over one with a single long full closure,
    and counting days alone treats a lane closure at night
    like a full closure at peak. Weighting each kind by
    the capacity it removes — full closure all of it,
    partial half, a lane a quarter — gives equivalent
    full-closure days, and dividing by the period states
    the share of the year the crossing was not really
    there. Multiplied by daily traffic, the same figure is
    the vehicle-days of demand the network had to place
    somewhere else, which is the number neighbouring
    bridges feel.
    """
    full_days = require_finite_range(full_closure_days, "full_closure_days", 0.0, 3_650.0)
    partial_days = require_finite_range(partial_closure_days, "partial_closure_days", 0.0, 3_650.0)
    lane_days = require_finite_range(lane_closure_days, "lane_closure_days", 0.0, 3_650.0)
    period = require_finite_range(period_days, "period_days", 1.0, 3_650.0)
    vehicles = require_finite_range(vehicles_per_day, "vehicles_per_day", 0.0, 1_000_000.0)
    equivalent_days = full_days + 0.5 * partial_days + 0.25 * lane_days
    burden_share = equivalent_days / period
    verdict = first_failure_state(
        (burden_share >= 0.25, "bridge_restricted_quarter_of_period"),
        (burden_share >= 0.1, "closure_burden_material"),
        (equivalent_days > 0.0, "closure_burden_light"),
        ok_state="no_closure_burden",
    )
    return state_result(
        verdict,
        equivalent_full_closure_days=round(equivalent_days, 2),
        burden_share_of_period=round(burden_share, 4),
        vehicle_days_displaced=round(equivalent_days * vehicles),
        unrestricted_days=round(max(period - equivalent_days, 0.0), 2),
    )


def diversion_capacity(
    *,
    diverted_vehicles_per_day: float,
    diversion_capacity_vehicles_per_day: float,
    diversion_extra_km: float,
    diversion_extra_minutes: float,
    emergency_route_uses_diversion: int,
) -> dict[str, Any]:
    """Whether the diversion can carry what the closure sends it.

    A closure plan that diverts traffic onto a road
    already near capacity exports the queue rather than
    removing it, and the receiving road's residents
    inherit a problem they were never consulted about.
    Utilisation of the diversion decides first; extra
    distance and time state the cost each diverted trip
    pays, which multiplied by volume is the closure's
    real price. An emergency route sharing the diversion
    outranks the arithmetic, because a saturated
    diversion delays ambulances, not just commuters.
    """
    diverted = require_finite_range(
        diverted_vehicles_per_day, "diverted_vehicles_per_day", 0.0, 1_000_000.0
    )
    capacity = require_finite_range(
        diversion_capacity_vehicles_per_day,
        "diversion_capacity_vehicles_per_day",
        1.0,
        1_000_000.0,
    )
    extra_km = require_finite_range(diversion_extra_km, "diversion_extra_km", 0.0, 1_000.0)
    extra_minutes = require_finite_range(
        diversion_extra_minutes, "diversion_extra_minutes", 0.0, 10_000.0
    )
    emergency = require_finite_range(
        float(emergency_route_uses_diversion), "emergency_route_uses_diversion", 0.0, 1.0
    )
    utilisation = diverted / capacity
    verdict = first_failure_state(
        (
            emergency >= 1.0 and utilisation >= 0.85,
            "emergency_route_on_saturated_diversion",
        ),
        (utilisation >= 1.0, "diversion_over_capacity"),
        (utilisation >= 0.85, "diversion_near_capacity_fragile"),
        (extra_minutes >= 30.0, "diversion_capacity_fine_cost_high"),
        ok_state="diversion_absorbs_closure",
    )
    return state_result(
        verdict,
        diversion_utilisation=round(utilisation, 4),
        extra_vehicle_km_per_day=round(diverted * extra_km, 2),
        extra_vehicle_hours_per_day=round(diverted * extra_minutes / 60.0, 2),
    )


def closure_notice_adequacy(
    *,
    notice_days_given: float,
    closure_days: float,
    freight_share_of_traffic: float,
    alternative_routes: int,
    notice_channels_used: int,
) -> dict[str, Any]:
    """Whether closure notice matches who must rearrange.

    A weekend closure noticed a month ahead is
    courtesy; a month closure noticed a weekend
    ahead strands freight contracts and school runs.
    Notice against duration states the proportion;
    freight share states who cannot improvise;
    channels state whether notice reached beyond
    the sign at the bridge.
    """
    notice = require_finite_range(notice_days_given, "notice_days_given", 0.0, 10_000.0)
    duration = require_finite_range(closure_days, "closure_days", 0.0, 10_000.0)
    freight = require_finite_range(freight_share_of_traffic, "freight_share_of_traffic", 0.0, 1.0)
    alternatives = require_finite_range(
        float(alternative_routes), "alternative_routes", 0.0, 10_000.0
    )
    channels = require_finite_range(float(notice_channels_used), "notice_channels_used", 0.0, 100.0)
    ratio = notice / duration if duration else 0.0
    verdict = first_failure_state(
        (duration >= 7.0 and notice < 7.0, "long_closure_short_notice"),
        (freight >= 0.3 and notice < 30.0, "freight_needs_months_notice"),
        (
            alternatives == 0 and notice < duration,
            "no_alternative_and_short_notice",
        ),
        (channels < 2, "notice_one_channel_only"),
        ok_state="closure_notice_adequate",
    )
    return state_result(
        verdict,
        notice_to_duration_ratio=round(ratio, 2),
        freight_share=freight,
        alternative_routes=int(alternatives),
    )
