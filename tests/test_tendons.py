"""Tendons: lift-off force, prestress loss, strand failure, grout."""

from __future__ import annotations

import pytest

from spanmark import tendons
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _tendon(store: Store, bridge_id: int, code: str = "T1") -> int:
    row = tendons.register_tendon(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="girder 1 web",
        duct_type="corrugated_steel",
        strand_count=12,
        strand_area_mm2=150.0,
        ultimate_strength_mpa=1860.0,
        jacking_force_kn=2400.0,
        length_m=58.0,
        grouted_on="2008-06-01",
        condition=7,
    )
    return int(row["id"])


def _lift_off(
    store: Store, tendon_id: int, force: float, broken: int = 0, void: float = 2.0
) -> None:
    tendons.record_lift_off(
        store,
        actor=ACTOR,
        tendon_id=tendon_id,
        measured_on="2026-01-15",
        lift_off_force_kn=force,
        broken_strands=broken,
        grout_void_pct=void,
        measured_by="sam",
    )


def test_unmeasured_tendon_reports_no_reading(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    assessed = tendons.tendon_assessment(store, _tendon(store, bridge_id))
    assert assessed["state"] == "no_reading"
    # 12 strands of 150 mm2 at 1860 MPa break at 3348 kN.
    assert assessed["breaking_force_kn"] == 3348.0
    assert assessed["stress_ratio"] is None
    assert assessed["loss_pct"] is None


def test_holding_and_excessive_loss_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    holding = _tendon(store, bridge_id, code="T1")
    _lift_off(store, holding, 2100.0)
    assessed = tendons.tendon_assessment(store, holding)
    assert assessed["state"] == "holding"
    assert assessed["loss_pct"] == 12.5
    assert assessed["stress_ratio"] == 0.627
    faded = _tendon(store, bridge_id, code="T2")
    _lift_off(store, faded, 1900.0)
    assessed = tendons.tendon_assessment(store, faded)
    assert assessed["state"] == "excessive_loss"
    assert assessed["loss_pct"] == 20.83


def test_broken_strands_raise_stress_on_survivors(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    mild = _tendon(store, bridge_id, code="T1")
    _lift_off(store, mild, 1800.0, broken=1)
    assessed = tendons.tendon_assessment(store, mild)
    assert assessed["state"] == "broken_strands"
    assert assessed["surviving_capacity_kn"] == 3069.0
    severe = _tendon(store, bridge_id, code="T2")
    _lift_off(store, severe, 2100.0, broken=2)
    assessed = tendons.tendon_assessment(store, severe)
    assert assessed["state"] == "strand_failure_overstressed"
    assert assessed["stress_ratio"] == 0.753


def test_overstressed_and_grout_void_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    tight = _tendon(store, bridge_id, code="T1")
    _lift_off(store, tight, 2400.0)
    assert tendons.tendon_assessment(store, tight)["state"] == "overstressed"
    hollow = _tendon(store, bridge_id, code="T2")
    _lift_off(store, hollow, 2200.0, void=8.0)
    assert tendons.tendon_assessment(store, hollow)["state"] == "grout_voids"


def test_attention_ranks_highest_stress_first(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    faded = _tendon(store, bridge_id, code="T1")
    _lift_off(store, faded, 1900.0)
    severe = _tendon(store, bridge_id, code="T2")
    _lift_off(store, severe, 2100.0, broken=2)
    holding = _tendon(store, bridge_id, code="T3")
    _lift_off(store, holding, 2100.0)
    attention = tendons.tendon_attention(store)
    assert attention["tendons_checked"] == 3
    assert [row["tendon_id"] for row in attention["items"]] == [severe, faded]


def test_jacking_beyond_breaking_share_is_refused(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    with pytest.raises(ValidationError, match="exceeds 85 percent"):
        tendons.register_tendon(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code="T9",
            location="girder 2 web",
            duct_type="plastic",
            strand_count=12,
            strand_area_mm2=150.0,
            ultimate_strength_mpa=1860.0,
            jacking_force_kn=3000.0,
            length_m=58.0,
            grouted_on="2008-06-01",
            condition=7,
        )


def test_duplicate_code_broken_overcount_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    tendon_id = _tendon(store, bridge_id)
    with pytest.raises(ConflictError, match="tendon code T1 already exists"):
        _tendon(store, bridge_id)
    with pytest.raises(ValidationError, match="broken_strands 13 exceeds"):
        _lift_off(store, tendon_id, 2000.0, broken=13)
    tendons.transition_tendon(store, actor=ACTOR, tendon_id=tendon_id, status="replaced")
    assert tendons.tendon_attention(store)["tendons_checked"] == 0
    with pytest.raises(ValidationError, match="tendon is replaced, not in service"):
        _lift_off(store, tendon_id, 2000.0)
    with pytest.raises(ValidationError, match="tendon is not in service"):
        tendons.tendon_assessment(store, tendon_id)
    assert [row["code"] for row in tendons.list_tendons(store, bridge_id)] == ["T1"]


def test_jacking_elongation_check() -> None:
    # 2000 kN over 30 m on 1500 mm2 at 195 GPa: 205.13 mm.
    predicted = tendons.jacking_elongation_mm(
        jacking_force_kn=2000.0, tendon_length_m=30.0, steel_area_mm2=1500.0
    )
    assert predicted == pytest.approx(205.13, abs=0.05)
    short = tendons.elongation_assessment(
        jacking_force_kn=2000.0,
        tendon_length_m=30.0,
        steel_area_mm2=1500.0,
        measured_elongation_mm=170.0,
    )
    assert short["state"] == "short_extension"
    good = tendons.elongation_assessment(
        jacking_force_kn=2000.0,
        tendon_length_m=30.0,
        steel_area_mm2=1500.0,
        measured_elongation_mm=205.0,
    )
    assert good["state"] == "acceptable"
