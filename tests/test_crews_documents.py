from __future__ import annotations

import pytest

from spanmark import crews, documents, work_orders
from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _approved_order(store: Store, bridge_id: int, code: str = "WO-1") -> dict:
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code=code,
        bridge_id=bridge_id,
        title="Repair",
        priority="normal",
        estimated_cents=50_000,
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    return order


def test_crew_booking_and_double_booking_conflict(store: Store) -> None:
    bridge = make_bridge(store)
    crew = crews.create_crew(
        store, actor=ACTOR, code="CREW-1", name="North", size=6, home_base="Depot"
    )
    first = _approved_order(store, bridge["id"], code="WO-1")
    second = _approved_order(store, bridge["id"], code="WO-2")
    booking = crews.book_crew(
        store,
        actor=ACTOR,
        crew_id=crew["id"],
        work_order_id=first["id"],
        starts_on="2026-04-01",
        ends_on="2026-04-05",
    )
    assert booking["status"] == "booked"
    with pytest.raises(ConflictError, match="already booked"):
        crews.book_crew(
            store,
            actor=ACTOR,
            crew_id=crew["id"],
            work_order_id=second["id"],
            starts_on="2026-04-03",
            ends_on="2026-04-08",
        )
    later = crews.book_crew(
        store,
        actor=ACTOR,
        crew_id=crew["id"],
        work_order_id=second["id"],
        starts_on="2026-04-06",
        ends_on="2026-04-08",
    )
    assert later["status"] == "booked"
    schedule = crews.crew_schedule(store, crew["id"], starts_on="2026-04-01", ends_on="2026-04-30")
    assert [row["work_code"] for row in schedule] == ["WO-1", "WO-2"]
    done = crews.transition_booking(store, actor=ACTOR, booking_id=booking["id"], status="done")
    assert done["status"] == "done"


def test_booking_requires_approved_work(store: Store) -> None:
    bridge = make_bridge(store)
    crew = crews.create_crew(
        store, actor=ACTOR, code="CREW-1", name="North", size=6, home_base="Depot"
    )
    draft = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-9",
        bridge_id=bridge["id"],
        title="Draft",
        priority="low",
        estimated_cents=1000,
    )
    with pytest.raises(StateError):
        crews.book_crew(
            store,
            actor=ACTOR,
            crew_id=crew["id"],
            work_order_id=draft["id"],
            starts_on="2026-04-01",
            ends_on="2026-04-02",
        )


def test_document_register_and_expiry(store: Store) -> None:
    bridge = make_bridge(store)
    document = documents.register_document(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="certificate",
        title="Safety certificate",
        reference="CERT-2026-1",
        issued_on="2026-01-01",
        expires_on="2026-03-01",
    )
    assert document["kind"] == "certificate"
    with pytest.raises(ValidationError, match="already registered"):
        documents.register_document(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="certificate",
            title="Copy",
            reference="CERT-2026-1",
            issued_on="2026-01-02",
        )
    expiring = documents.expiring_documents(store, as_of="2026-02-01")
    assert expiring[0]["days_left"] == 28
    coverage = {row["kind"]: row["bridges_missing"] for row in documents.document_coverage(store)}
    assert coverage["certificate"] == 0
    assert coverage["drawing"] == 1
