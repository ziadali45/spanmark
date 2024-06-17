"""Quality checks for unmeasured and stale component readings."""

from __future__ import annotations

from spanmark import bearings, cables, quality
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _bearing(store: Store, bridge_id: int) -> int:
    row = bearings.register_bearing(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="B1",
        location="pier 1",
        bearing_type="pot",
        installed_on="2010-01-01",
        design_life_years=30,
        vertical_capacity_kn=5000.0,
        condition=7,
    )
    return int(row["id"])


def _cable(store: Store, bridge_id: int) -> int:
    row = cables.register_cable(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code="S1",
        plane="double_edge",
        anchor_location="deck chainage 42",
        strand_count=37,
        design_tension_kn=2000.0,
        installed_on="2010-05-01",
        condition=8,
    )
    return int(row["id"])


def test_unmeasured_components_listed_until_reading_recorded(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    bearing_id = _bearing(store, bridge_id)
    _cable(store, bridge_id)
    rows = quality.components_without_readings(store)
    assert [(row["register"], row["code"]) for row in rows] == [
        ("bearing", "B1"),
        ("cable", "S1"),
    ]
    bearings.record_offset(
        store,
        actor=ACTOR,
        bearing_id=bearing_id,
        measured_on="2026-01-01",
        offset_mm=2.0,
        rotation_mrad=0.0,
        measured_by="sam",
    )
    rows = quality.components_without_readings(store)
    assert [(row["register"], row["code"]) for row in rows] == [("cable", "S1")]


def test_stale_readings_flagged_by_age(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    bearing_id = _bearing(store, bridge_id)
    cable_id = _cable(store, bridge_id)
    bearings.record_offset(
        store,
        actor=ACTOR,
        bearing_id=bearing_id,
        measured_on="2020-01-01",
        offset_mm=2.0,
        rotation_mrad=0.0,
        measured_by="sam",
    )
    cables.record_tension(
        store,
        actor=ACTOR,
        cable_id=cable_id,
        measured_on="2025-06-01",
        tension_kn=2000.0,
        broken_wires=0,
        measured_by="sam",
    )
    rows = quality.stale_component_readings(store, as_of="2026-01-01")
    assert len(rows) == 1
    assert rows[0]["register"] == "bearing"
    assert rows[0]["latest_on"] == "2020-01-01"
    assert rows[0]["age_days"] == 2192


def test_quality_report_counts_component_gaps(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    _bearing(store, bridge_id)
    report = quality.quality_report(store, as_of="2026-01-01")
    assert report["checks"]["components_without_readings"] == 1
    assert report["checks"]["stale_component_readings"] == 0
