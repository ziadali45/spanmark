"""Fenders: rating utilisation, permanent set, berthing energy."""

from __future__ import annotations

import pytest

from spanmark import fenders
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _fender(store: Store, bridge_id: int, code: str = "F1") -> int:
    row = fenders.register_fender(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="pier 2 north face",
        fender_type="cone",
        rated_energy_kj=800.0,
        rated_reaction_kn=1200.0,
        rated_deflection_mm=1000.0,
        design_vessel_tonnes=20_000.0,
        installed_on="2016-04-01",
        condition=8,
    )
    return int(row["id"])


def _read(
    store: Store, fender_id: int, deflection: float, set_mm: float = 20.0, damage: float = 5.0
) -> None:
    fenders.record_deflection(
        store,
        actor=ACTOR,
        fender_id=fender_id,
        measured_on="2026-03-01",
        deflection_mm=deflection,
        permanent_set_mm=set_mm,
        panel_damage_pct=damage,
        measured_by="sam",
    )


def test_assessment_states_and_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sound = _fender(store, bridge_id, "F1")
    _read(store, sound, 500.0)
    assessed = fenders.fender_assessment(store, sound)
    assert assessed["state"] == "sound"
    assert assessed["utilisation"] == pytest.approx(0.5)
    assert assessed["estimated_reaction_kn"] == pytest.approx(600.0)
    assert assessed["absorbed_energy_kj"] == pytest.approx(200.0)
    over = _fender(store, bridge_id, "F2")
    _read(store, over, 1150.0)
    set_alert = _fender(store, bridge_id, "F3")
    _read(store, set_alert, 600.0, set_mm=150.0)
    unmeasured = _fender(store, bridge_id, "F4")
    assert fenders.fender_assessment(store, over)["state"] == "over_deflected"
    assert fenders.fender_assessment(store, set_alert)["state"] == "permanent_set_alert"
    assert fenders.fender_assessment(store, unmeasured)["state"] == "no_reading"
    attention = fenders.fender_attention(store)
    assert attention["fenders_checked"] == 4
    assert [row["fender_id"] for row in attention["items"]] == [over, set_alert]


def test_berthing_energy_and_registration_guards(store: Store) -> None:
    energy = fenders.berthing_energy_kj(
        vessel_tonnes=20_000.0,
        approach_velocity_m_s=0.15,
        eccentricity_factor=0.6,
        added_mass_factor=1.4,
        softness_factor=0.9,
    )
    assert energy == pytest.approx(170.1, abs=0.5)
    bridge_id = int(make_bridge(store)["id"])
    fender_id = _fender(store, bridge_id)
    with pytest.raises(ConflictError, match="fender code F1 already exists"):
        _fender(store, bridge_id)
    fenders.transition_fender(store, actor=ACTOR, fender_id=fender_id, status="removed")
    with pytest.raises(ValidationError, match="fender is not in service"):
        fenders.fender_assessment(store, fender_id)
    assert [row["code"] for row in fenders.list_fenders(store, bridge_id)] == ["F1"]


def test_design_berthing_energy_and_count() -> None:
    result = fenders.design_berthing_energy_kj(
        vessel_tonnes=10_000.0,
        approach_velocity_m_s=0.2,
        eccentricity_factor=0.8,
        added_mass_factor=1.2,
        softness_factor=0.9,
        vessel_class="large",
    )
    # Normal: 0.5*10000*0.04*0.8*1.2*0.9 = 172.8 kJ; abnormal x2.
    assert result["normal_energy_kj"] == pytest.approx(172.8)
    assert result["design_energy_kj"] == pytest.approx(345.6)
    assert fenders.fenders_required(design_energy_kj=345.6, rated_energy_kj=200.0) == 2
    assert fenders.fenders_required(design_energy_kj=400.0, rated_energy_kj=200.0) == 2
    assert fenders.fenders_required(design_energy_kj=401.0, rated_energy_kj=200.0) == 3
