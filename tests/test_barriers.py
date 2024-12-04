from __future__ import annotations

import pytest

from spanmark import barriers, traffic
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _barrier(
    store: Store, bridge_id: int, code: str = "P-1", containment: str = "N2"
) -> dict[str, object]:
    return barriers.register_barrier(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        side="north",
        barrier_type="steel_beam",
        containment=containment,
        length_m=120.0,
        height_m=1.1,
        installed_on="2016-04-01",
        condition=7,
    )


def _count(store: Store, bridge_id: int, vehicles: int, trucks_pct: float) -> None:
    traffic.record_count(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        counted_on="2026-01-01",
        vehicles_per_day=vehicles,
        trucks_pct=trucks_pct,
        method="automatic",
    )


def test_required_containment_thresholds() -> None:
    assert barriers.required_containment(100) == "N1"
    assert barriers.required_containment(500) == "N2"
    assert barriers.required_containment(2000) == "H1"
    assert barriers.required_containment(5000) == "H2"


def test_barrier_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    barrier = _barrier(store, int(bridge["id"]))
    unknown = barriers.barrier_assessment(store, int(barrier["id"]))
    assert unknown["state"] == "unknown_exposure"

    _count(store, int(bridge["id"]), 20000, 30.0)
    under = barriers.barrier_assessment(store, int(barrier["id"]))
    assert under["trucks_per_day"] == 6000.0
    assert under["required_containment"] == "H2"
    assert under["state"] == "under_contained"

    impact = barriers.record_impact(
        store,
        actor=ACTOR,
        barrier_id=int(barrier["id"]),
        struck_on="2026-02-01",
        damaged_length_m=12.0,
        reported_by="sam",
    )
    damaged = barriers.barrier_assessment(store, int(barrier["id"]))
    assert damaged["state"] == "damaged"
    assert damaged["unrepaired_m"] == 12.0
    barriers.repair_impact(
        store, actor=ACTOR, impact_id=int(impact["id"]), repaired_on="2026-02-10"
    )
    assert barriers.barrier_assessment(store, int(barrier["id"]))["unrepaired_m"] == 0.0


def test_barrier_attention_and_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    _barrier(store, int(bridge["id"]))
    _count(store, int(bridge["id"]), 20000, 30.0)
    result = barriers.barrier_attention(store)
    assert result["barriers_checked"] == 1
    assert result["needing_attention"] == 1
    assert result["items"][0]["state"] == "under_contained"
    with pytest.raises(ConflictError):
        _barrier(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        barriers.record_impact(
            store,
            actor=ACTOR,
            barrier_id=1,
            struck_on="2026-02-01",
            damaged_length_m=999.0,
            reported_by="sam",
        )


def test_working_width_clearance() -> None:
    result = barriers.working_width_assessment(working_width_class="W4", clearance_behind_m=2.0)
    assert result["working_width_m"] == 1.3
    assert result["state"] == "acceptable"
    tight = barriers.working_width_assessment(working_width_class="W6", clearance_behind_m=1.0)
    assert tight["state"] == "working_width_exceeds_clearance"
