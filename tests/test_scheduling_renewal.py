from __future__ import annotations

from spanmark import contractors, renewal, scheduling, structure, work_orders
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_span


def _scheduled_order(
    store: Store, bridge_id: int, contractor_id: int, code: str, start: str, end: str
) -> dict:
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code=code,
        bridge_id=bridge_id,
        title=f"Work {code}",
        priority="normal",
        estimated_cents=10_000,
        planned_start=start,
        planned_end=end,
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    return work_orders.assign_contractor(
        store,
        actor=ACTOR,
        order_id=order["id"],
        contractor_id=contractor_id,
        start_on=start,
    )


def test_contractor_overlap_detection(store: Store) -> None:
    bridge = make_bridge(store)
    contractor = contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry="2027-12-31",
    )
    _scheduled_order(store, bridge["id"], contractor["id"], "WO-1", "2026-04-01", "2026-04-10")
    _scheduled_order(store, bridge["id"], contractor["id"], "WO-2", "2026-04-05", "2026-04-15")
    overlaps = scheduling.contractor_overlaps(store)
    assert len(overlaps) == 1
    assert overlaps[0]["first_code"] == "WO-1"
    calendar = scheduling.contractor_calendar(
        store, contractor["id"], starts_on="2026-04-01", ends_on="2026-04-30"
    )
    assert [row["code"] for row in calendar] == ["WO-1", "WO-2"]
    bridge_calendar = scheduling.bridge_work_calendar(
        store, bridge["id"], starts_on="2026-04-01", ends_on="2026-04-30"
    )
    assert len(bridge_calendar) == 2
    assert bridge_calendar[0]["item"] == "work"


def test_crew_day_route_orders_square() -> None:
    result = scheduling.crew_day_route(
        depot=(0.0, 0.0),
        visits=[("C", 0.0, 4.0), ("B", 3.0, 4.0), ("A", 3.0, 0.0)],
    )
    assert result["order"] == ["A", "B", "C"]
    assert result["route_km"] == 14.0
    assert result["longest_leg_km"] == 4.0


def test_crew_day_route_single_visit_returns_home() -> None:
    result = scheduling.crew_day_route(depot=(0.0, 0.0), visits=[("only", 6.0, 8.0)])
    assert result["order"] == ["only"]
    assert result["route_km"] == 20.0
    assert result["longest_leg_km"] == 10.0


def test_renewal_candidates_from_severe_share(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=40.0,
        cs2=30.0,
        cs3=20.0,
        cs4=10.0,
    )
    candidates = renewal.renewal_candidates(store, horizon_years=10, threshold_pct=15.0)
    assert len(candidates) == 1
    assert candidates[0]["current_cs4_pct"] == 10.0
    assert candidates[0]["forecast_cs4_pct"] >= 15.0
    assert candidates[0]["estimated_cents"] > 0
    programme = renewal.renewal_programme(store, horizon_years=10)
    assert programme["candidates"] == 1
    assert programme["by_bridge_cents"]["BR-001"] == programme["total_estimated_cents"]


def test_renewal_empty_when_healthy(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="deck",
        quantity=100.0,
        unit="m2",
        cs1=98.0,
        cs2=2.0,
        cs3=0.0,
        cs4=0.0,
    )
    assert renewal.renewal_candidates(store, horizon_years=5) == []
