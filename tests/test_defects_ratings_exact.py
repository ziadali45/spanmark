from __future__ import annotations

import pytest

from spanmark import defects, ratings
from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_defect_lifecycle_and_terminal_state(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defect = defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=1,
        discovered_on="2026-01-15",
        description="Through crack",
        estimated_cost_cents=250_000,
    )
    assert defect["status"] == "open"
    monitored = defects.transition_defect(
        store, actor=ACTOR, defect_id=defect["id"], status="monitor"
    )
    assert monitored["status"] == "monitor"
    with pytest.raises(StateError):
        defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="repaired")
    defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="repair_planned")
    repaired = defects.transition_defect(
        store, actor=ACTOR, defect_id=defect["id"], status="repaired"
    )
    assert repaired["status"] == "repaired"
    assert defects.list_defects(store, status="repaired")[0]["id"] == defect["id"]


def test_rating_nesting_and_current_window(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="inventory_t"):
        ratings.record_rating(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            method="lrfd",
            inventory_t=50.0,
            operating_t=40.0,
            engineer="erin",
            effective_on="2026-01-01",
            expires_on="2028-01-01",
        )
    rating = ratings.record_rating(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        method="lrfd",
        inventory_t=32.0,
        operating_t=45.0,
        posted_t=32.0,
        engineer="erin",
        effective_on="2026-01-01",
        expires_on="2028-01-01",
    )
    current = ratings.current_rating(store, bridge["id"], as_of="2026-06-01")
    assert current is not None
    assert current["id"] == rating["id"]
    assert ratings.current_rating(store, bridge["id"], as_of="2028-01-02") is None
    expiring = ratings.expiring_ratings(store, as_of="2027-12-01", within_days=60)
    assert expiring[0]["bridge_code"] == bridge["code"]


def test_posting_consistency_sign_above_operating() -> None:
    result = ratings.posting_consistency(
        inventory_tonnes=36.0,
        operating_tonnes=45.0,
        posted_tonnes=50.0,
        heaviest_regular_tonnes=40.0,
        detour_km=18.0,
    )
    assert result["posting_headroom_tonnes"] == 10.0
    assert result["state"] == "posted_above_operating_rating_correct_sign"
