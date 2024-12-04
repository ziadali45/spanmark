"""Ground anchors: load retained at lift-off, corrosion, movement."""

from __future__ import annotations

import pytest

from spanmark import anchors
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _anchor(store: Store, bridge_id: int, code: str = "A1") -> int:
    row = anchors.register_anchor(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="west abutment wing wall",
        anchor_type="strand",
        design_load_kn=1000.0,
        lock_off_load_kn=800.0,
        free_length_m=12.0,
        bonded_length_m=8.0,
        installed_on="2014-09-01",
        condition=8,
    )
    return int(row["id"])


def _lift(
    store: Store,
    anchor_id: int,
    load: float,
    displacement: float = 8.0,
    corrosion: float = 2.0,
) -> None:
    anchors.record_lift_off(
        store,
        actor=ACTOR,
        anchor_id=anchor_id,
        measured_on="2026-02-01",
        lift_off_load_kn=load,
        head_displacement_mm=displacement,
        corrosion_pct=corrosion,
        measured_by="sam",
    )


def test_assessment_states_and_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sound = _anchor(store, bridge_id, "A1")
    _lift(store, sound, 760.0)
    assessed = anchors.anchor_assessment(store, sound)
    assert assessed["state"] == "sound"
    assert assessed["load_loss_pct"] == pytest.approx(5.0)
    assert assessed["design_utilisation"] == pytest.approx(0.76)
    creeping = _anchor(store, bridge_id, "A2")
    _lift(store, creeping, 640.0)
    corroded = _anchor(store, bridge_id, "A3")
    _lift(store, corroded, 780.0, corrosion=16.0)
    unmeasured = _anchor(store, bridge_id, "A4")
    assert anchors.anchor_assessment(store, creeping)["state"] == "load_loss_alert"
    assert anchors.anchor_assessment(store, corroded)["state"] == "corrosion_alert"
    assert anchors.anchor_assessment(store, unmeasured)["state"] == "no_reading"
    attention = anchors.anchor_attention(store)
    assert attention["anchors_checked"] == 4
    assert [row["anchor_id"] for row in attention["items"]] == [creeping, corroded]


def test_registration_guards_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    anchor_id = _anchor(store, bridge_id)
    with pytest.raises(ConflictError, match="ground anchor code A1 already exists"):
        _anchor(store, bridge_id)
    anchors.transition_anchor(store, actor=ACTOR, anchor_id=anchor_id, status="removed")
    with pytest.raises(ValidationError, match="ground anchor is not in service"):
        anchors.anchor_assessment(store, anchor_id)
    assert [row["code"] for row in anchors.list_anchors(store, bridge_id)] == ["A1"]


def test_bond_capacity_and_required_length() -> None:
    capacity = anchors.bond_capacity_kn(
        borehole_diameter_m=0.15, bonded_length_m=8.0, ground_class="rock"
    )
    # 800 kPa * pi * 0.15 * 8 / 2 = 1507.96 kN.
    assert capacity == pytest.approx(1507.96, abs=0.1)
    length = anchors.required_bonded_length_m(
        working_load_kn=capacity, borehole_diameter_m=0.15, ground_class="rock"
    )
    assert length == pytest.approx(8.0, abs=0.01)
    with pytest.raises(ValidationError, match="ground_class must be one of"):
        anchors.bond_capacity_kn(borehole_diameter_m=0.15, bonded_length_m=8.0, ground_class="peat")
