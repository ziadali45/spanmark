"""Component lifecycle: retirement is terminal, sealing is not."""

from __future__ import annotations

import pytest

from spanmark import bearings, joints
from spanmark.errors import StateError, ValidationError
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
        installed_on="2000-01-01",
        design_life_years=25,
        vertical_capacity_kn=5000.0,
        condition=6,
    )
    return int(row["id"])


def test_replaced_bearing_leaves_programme_and_refuses_readings(store: Store) -> None:
    bridge = make_bridge(store)
    bearing_id = _bearing(store, int(bridge["id"]))
    before = bearings.replacement_programme(store, as_of="2026-01-01", horizon_years=10)
    assert before["bearings_due"] == 1
    moved = bearings.transition_bearing(
        store, actor=ACTOR, bearing_id=bearing_id, status="replaced"
    )
    assert moved["status"] == "replaced"
    after = bearings.replacement_programme(store, as_of="2026-01-01", horizon_years=10)
    assert after["bearings_due"] == 0
    assert after["total_cents"] == 0
    with pytest.raises(ValidationError, match="bearing is replaced, not in service"):
        bearings.record_offset(
            store,
            actor=ACTOR,
            bearing_id=bearing_id,
            measured_on="2026-01-02",
            offset_mm=1.0,
            rotation_mrad=0.0,
            measured_by="sam",
        )


def test_terminal_status_cannot_return(store: Store) -> None:
    bridge = make_bridge(store)
    bearing_id = _bearing(store, int(bridge["id"]))
    bearings.transition_bearing(store, actor=ACTOR, bearing_id=bearing_id, status="removed")
    with pytest.raises(StateError, match="bearing cannot move from removed to in_service"):
        bearings.transition_bearing(store, actor=ACTOR, bearing_id=bearing_id, status="in_service")
    with pytest.raises(ValidationError, match="status must be one of"):
        bearings.transition_bearing(store, actor=ACTOR, bearing_id=bearing_id, status="gone")


def test_joint_sealing_is_reversible_but_blocks_readings(store: Store) -> None:
    bridge = make_bridge(store)
    joint = joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=int(bridge["id"]),
        code="J1",
        location="abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-06-01",
        condition=7,
    )
    joint_id = int(joint["id"])
    sealed = joints.transition_joint(store, actor=ACTOR, joint_id=joint_id, status="sealed")
    assert sealed["status"] == "sealed"
    with pytest.raises(ValidationError, match="joint is sealed, not in service"):
        joints.record_reading(
            store,
            actor=ACTOR,
            joint_id=joint_id,
            measured_on="2026-01-02",
            gap_mm=40.0,
            temperature_c=20.0,
            measured_by="sam",
        )
    back = joints.transition_joint(store, actor=ACTOR, joint_id=joint_id, status="in_service")
    assert back["status"] == "in_service"
    reading = joints.record_reading(
        store,
        actor=ACTOR,
        joint_id=joint_id,
        measured_on="2026-01-03",
        gap_mm=40.0,
        temperature_c=20.0,
        measured_by="sam",
    )
    assert reading["gap_mm"] == 40.0
