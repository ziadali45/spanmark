"""Retired components leave attention lists; moves are audited."""

from __future__ import annotations

from spanmark import barriers, bearings, coatings, drainage
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_retired_coating_leaves_recoat_programme(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    coating = coatings.register_coating(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="C1",
        zone="girder",
        system="galvanised",
        applied_on="2000-01-01",
        expected_life_years=10,
        area_m2=100.0,
        dry_film_um=200,
        condition=4,
    )
    assert coatings.recoat_programme(store, as_of="2026-01-01")["zones_due"] == 1
    coatings.transition_coating(
        store, actor=ACTOR, coating_id=int(coating["id"]), status="replaced"
    )
    assert coatings.recoat_programme(store, as_of="2026-01-01")["zones_due"] == 0


def test_removed_drainage_leaves_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    asset = drainage.register_drainage(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="D1",
        kind="gully",
        location="deck",
        catchment_m2=500.0,
        runoff_coefficient=0.9,
        capacity_l_s=1.0,
        installed_on="2010-01-01",
        condition=3,
    )
    assert drainage.drainage_attention(store)["needing_attention"] == 1
    drainage.transition_drainage(store, actor=ACTOR, drainage_id=int(asset["id"]), status="removed")
    attention = drainage.drainage_attention(store)
    assert attention["assets_checked"] == 0
    assert attention["needing_attention"] == 0


def test_replaced_barrier_leaves_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    barrier = barriers.register_barrier(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="S1",
        side="north",
        barrier_type="steel_beam",
        containment="N1",
        length_m=100.0,
        height_m=0.6,
        installed_on="2010-01-01",
        condition=5,
    )
    barriers.record_impact(
        store,
        actor=ACTOR,
        barrier_id=int(barrier["id"]),
        struck_on="2026-01-01",
        damaged_length_m=10.0,
        reported_by="sam",
    )
    assert barriers.barrier_attention(store)["needing_attention"] == 1
    barriers.transition_barrier(
        store, actor=ACTOR, barrier_id=int(barrier["id"]), status="replaced"
    )
    assert barriers.barrier_attention(store)["needing_attention"] == 0


def test_lifecycle_moves_are_audited(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    bearing = bearings.register_bearing(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="B1",
        location="pier 1",
        bearing_type="pot",
        installed_on="2000-01-01",
        design_life_years=25,
        vertical_capacity_kn=5000.0,
        condition=6,
    )
    bearings.transition_bearing(
        store, actor=ACTOR, bearing_id=int(bearing["id"]), status="replaced"
    )
    rows = store.fetch_all(
        "SELECT actor, action, entity, detail FROM audit_log WHERE action = 'status'"
    )
    assert rows == [
        {
            "actor": ACTOR,
            "action": "status",
            "entity": "bearing",
            "detail": "in_service -> replaced",
        }
    ]
