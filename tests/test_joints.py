from __future__ import annotations

import pytest

from spanmark import joints
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _joint(store: Store, bridge_id: int, code: str = "EJ-1") -> dict[str, object]:
    return joints.register_joint(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="north abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2020-05-01",
        condition=7,
    )


def test_reference_gap_corrects_for_temperature() -> None:
    # 120 m deck: 12e-6 * 120000 mm * 10 C = 14.4 mm of growth.
    assert joints.reference_gap_mm(25.6, 30.0, 120.0) == 40.0
    assert joints.reference_gap_mm(54.4, 10.0, 120.0) == 40.0
    assert joints.reference_gap_mm(40.0, 20.0, 120.0) == 40.0


def test_joint_assessment_moving(store: Store) -> None:
    bridge = make_bridge(store)
    joint = _joint(store, int(bridge["id"]))
    joints.record_reading(
        store,
        actor=ACTOR,
        joint_id=int(joint["id"]),
        measured_on="2026-06-01",
        gap_mm=25.6,
        temperature_c=30.0,
        measured_by="sam",
    )
    result = joints.joint_assessment(store, int(joint["id"]), as_of="2026-06-15")
    assert result["state"] == "moving"
    assert result["reference_gap_mm"] == 40.0
    assert result["opening_margin_mm"] == 40.0
    assert result["reading_age_days"] == 14
    assert joints.joints_needing_attention(store, as_of="2026-06-15") == []


def test_joint_attention_states(store: Store) -> None:
    bridge = make_bridge(store)
    closing = _joint(store, int(bridge["id"]), code="EJ-CLOSE")
    joints.record_reading(
        store,
        actor=ACTOR,
        joint_id=int(closing["id"]),
        measured_on="2026-06-01",
        gap_mm=3.0,
        temperature_c=20.0,
        measured_by="sam",
    )
    unread = _joint(store, int(bridge["id"]), code="EJ-NEW")
    stale = _joint(store, int(bridge["id"]), code="EJ-OLD")
    joints.record_reading(
        store,
        actor=ACTOR,
        joint_id=int(stale["id"]),
        measured_on="2024-01-01",
        gap_mm=40.0,
        temperature_c=20.0,
        measured_by="sam",
    )
    attention = joints.joints_needing_attention(store, as_of="2026-06-15")
    states = {row["code"]: row["state"] for row in attention}
    assert states == {
        "EJ-CLOSE": "closure_risk",
        "EJ-NEW": "no_reading",
        "EJ-OLD": "stale_reading",
    }
    assert unread["status"] == "in_service"


def test_joint_validation_and_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    joint = _joint(store, int(bridge["id"]))
    with pytest.raises(ConflictError):
        _joint(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        joints.record_reading(
            store,
            actor=ACTOR,
            joint_id=int(joint["id"]),
            measured_on="2026-06-01",
            gap_mm=-1.0,
            temperature_c=20.0,
            measured_by="sam",
        )
    with pytest.raises(ValidationError):
        joints.record_reading(
            store,
            actor=ACTOR,
            joint_id=int(joint["id"]),
            measured_on="2026-06-01",
            gap_mm=40.0,
            temperature_c=99.0,
            measured_by="sam",
        )
    assert [row["code"] for row in joints.list_joints(store, int(bridge["id"]))] == ["EJ-1"]


def test_preset_gap_centres_the_swing() -> None:
    result = joints.preset_assessment(
        movement_capacity_mm=100.0,
        bridge_length_m=100.0,
        installation_temperature_c=20.0,
        min_temperature_c=-10.0,
        max_temperature_c=40.0,
    )
    # Swing 60 mm in 100 mm capacity leaves 20 mm each end.
    assert result["thermal_swing_mm"] == 60.0
    assert result["gap_at_max_temperature_mm"] == 20.0
    assert result["gap_at_min_temperature_mm"] == 80.0
    assert result["preset_gap_mm"] == result["reference_gap_mm"]
    assert result["state"] == "acceptable"
    # Round trip: gap at temperature corrected back is reference.
    gap = joints.gap_at_temperature_mm(44.0, 35.0, 100.0)
    assert joints.reference_gap_mm(gap, 35.0, 100.0) == 44.0


def test_seal_compression_range() -> None:
    result = joints.seal_assessment(
        seal_width_mm=100.0,
        gap_at_max_temperature_mm_value=50.0,
        gap_at_min_temperature_mm_value=80.0,
    )
    assert result["compression_at_widest_pct"] == 20.0
    assert result["compression_at_narrowest_pct"] == 50.0
    assert result["state"] == "acceptable"
    loose = joints.seal_assessment(
        seal_width_mm=100.0,
        gap_at_max_temperature_mm_value=50.0,
        gap_at_min_temperature_mm_value=90.0,
    )
    assert loose["state"] == "seal_loses_contact"


def test_finger_joint_engagement() -> None:
    # 200 mm teeth, 120 engaged, 10% debris: clear 108 mm,
    # share 0.54, remaining travel 92 mm.
    sound = joints.finger_joint_assessment(
        tooth_length_mm=200.0,
        engagement_mm=120.0,
        vertical_step_mm=2.0,
        debris_fill_pct=10.0,
        movement_demand_mm=50.0,
    )
    assert sound["clear_engagement_mm"] == 108.0
    assert sound["engagement_share"] == 0.54
    assert sound["state"] == "finger_joint_sound"
    disengaging = joints.finger_joint_assessment(
        tooth_length_mm=200.0,
        engagement_mm=60.0,
        vertical_step_mm=2.0,
        debris_fill_pct=0.0,
        movement_demand_mm=50.0,
    )
    assert disengaging["state"] == "teeth_disengaging"
    stepped = joints.finger_joint_assessment(
        tooth_length_mm=200.0,
        engagement_mm=120.0,
        vertical_step_mm=9.0,
        debris_fill_pct=0.0,
        movement_demand_mm=50.0,
    )
    assert stepped["state"] == "finger_step_hammering"


def test_joint_drainage_trough() -> None:
    # 36 mm/h over 1,000 m2 through a sound seal (2%
    # leakage) is 36,000 * 0.02 / 3,600 = 0.2 litres/s.
    sound = joints.joint_drainage_assessment(
        seal_condition="sound",
        rainfall_mm_per_hour=36.0,
        deck_catchment_m2=1000.0,
        trough_capacity_litres_s=5.0,
        downpipe_capacity_litres_s=4.0,
        debris_blockage_pct=0.0,
    )
    assert sound["leakage_inflow_litres_s"] == 0.2
    assert sound["utilisation"] == 0.05
    assert sound["state"] == "joint_drainage_adequate"
    # A missing seal passes all of it: 10 litres/s into a
    # 5 litre trough half blocked to 2.5 effective.
    missing = joints.joint_drainage_assessment(
        seal_condition="missing",
        rainfall_mm_per_hour=36.0,
        deck_catchment_m2=1000.0,
        trough_capacity_litres_s=5.0,
        downpipe_capacity_litres_s=4.0,
        debris_blockage_pct=50.0,
    )
    assert missing["leakage_inflow_litres_s"] == 10.0
    assert missing["effective_trough_litres_s"] == 2.5
    assert missing["utilisation"] == 4.0
    assert missing["state"] == "joint_drainage_overwhelmed"
    split = joints.joint_drainage_assessment(
        seal_condition="split",
        rainfall_mm_per_hour=10.0,
        deck_catchment_m2=500.0,
        trough_capacity_litres_s=50.0,
        downpipe_capacity_litres_s=40.0,
        debris_blockage_pct=0.0,
    )
    assert split["state"] == "seal_failed_replace_before_winter"
    unknown = joints.joint_drainage_assessment(
        seal_condition="patched",
        rainfall_mm_per_hour=10.0,
        deck_catchment_m2=500.0,
        trough_capacity_litres_s=50.0,
        downpipe_capacity_litres_s=40.0,
        debris_blockage_pct=0.0,
    )
    assert unknown["state"] == "seal_condition_unknown_missing_assumed"
