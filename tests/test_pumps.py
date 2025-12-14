from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import pumps
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _pump(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="DP-1",
        location="south underpass sump",
        pump_type="submersible",
        rated_flow_l_s=120.0,
        rated_head_m=8.0,
        motor_kw=15.0,
        design_life_years=15,
        renewal_cost_cents=2_500_000,
        installed_on="2022-06-01",
        condition=7,
    )
    fields.update(overrides)
    return pumps.register_pump(store, **fields)


def test_register_record_list_and_retire_pump(store: Store) -> None:
    bridge = make_bridge(store)
    pump = _pump(store, int(bridge["id"]))
    reading = pumps.record_run(
        store,
        actor=ACTOR,
        pump_id=int(pump["id"]),
        measured_on="2026-01-01",
        flow_l_s=110.0,
        head_m=7.5,
        current_a=28.0,
        vibration_mm_s=2.1,
        starts_per_hour=4.0,
        measured_by="sam",
    )
    assert reading["flow_l_s"] == pytest.approx(110.0)
    assert [row["code"] for row in pumps.list_pumps(store, int(bridge["id"]))] == ["DP-1"]
    retired = pumps.transition_pump(store, actor=ACTOR, pump_id=int(pump["id"]), status="replaced")
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _pump(store, int(bridge["id"]), code="DP-2", pump_type="bucket")


def _run(store: Store, pump_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        pump_id=pump_id,
        measured_on="2026-01-01",
        flow_l_s=110.0,
        head_m=7.5,
        current_a=28.0,
        vibration_mm_s=2.1,
        starts_per_hour=4.0,
        measured_by="sam",
    )
    fields.update(overrides)
    pumps.record_run(store, **fields)


def test_pump_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    pump = _pump(store, int(bridge["id"]))
    pump_id = int(pump["id"])
    assert pumps.pump_assessment(store, pump_id, as_of="2026-06-01")["state"] == "no_run_recorded"
    _run(store, pump_id, flow_l_s=80.0)
    worn = pumps.pump_assessment(store, pump_id, as_of="2026-06-01")
    assert worn["state"] == "flow_below_rating"
    assert worn["flow_share"] == pytest.approx(0.667)
    _run(store, pump_id, measured_on="2026-02-01", vibration_mm_s=9.0)
    assert pumps.pump_assessment(store, pump_id, as_of="2026-06-01")["state"] == "vibration_high"
    _run(store, pump_id, measured_on="2026-03-01", starts_per_hour=14.0)
    assert (
        pumps.pump_assessment(store, pump_id, as_of="2026-06-01")["state"] == "starts_per_hour_high"
    )
    _run(store, pump_id, measured_on="2026-04-01")
    assert pumps.pump_assessment(store, pump_id, as_of="2026-06-01")["state"] == "sound"


def test_pump_attention_and_renewal(store: Store) -> None:
    bridge = make_bridge(store)
    worn = _pump(store, int(bridge["id"]), code="DP-1", installed_on="2005-01-01")
    sound = _pump(store, int(bridge["id"]), code="DP-2")
    _run(store, int(worn["id"]), flow_l_s=70.0)
    _run(store, int(sound["id"]))
    attention = pumps.pump_attention(store, as_of="2026-06-01")
    assert attention["pumps_checked"] == 2
    assert [row["code"] for row in attention["items"]] == ["DP-1"]
    programme = pumps.renewal_programme(store, as_of="2026-06-01", horizon_years=10)
    assert programme["pumps_due"] >= 1


def test_station_readiness_verdicts(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    assert pumps.station_readiness(store, bridge_id, as_of="2026-06-01")["verdict"] == "no_pumps"
    worn = _pump(store, bridge_id, code="DP-1")
    assert pumps.station_readiness(store, bridge_id, as_of="2026-06-01")["verdict"] == "unproven"
    _run(store, int(worn["id"]), flow_l_s=70.0)
    assert pumps.station_readiness(store, bridge_id, as_of="2026-06-01")["verdict"] == "not_ready"
    sound = _pump(store, bridge_id, code="DP-2")
    _run(store, int(sound["id"]))
    readiness = pumps.station_readiness(store, bridge_id, as_of="2026-06-01")
    assert readiness["verdict"] == "degraded"
    assert readiness["failed"] == ["DP-1"]
    fleet = pumps.fleet_station_readiness(store, as_of="2026-06-01")
    assert fleet["bridges_checked"] == 1
    assert len(fleet["degraded"]) == 1


def test_pump_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "pumps.db"
    base = ["--db", str(db), "--actor", "alice", "--json"]
    assert main([*base, "demo", "seed"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "pump",
                "add",
                "1",
                "--code",
                "DP-CLI",
                "--location",
                "north sump",
                "--pump-type",
                "axial",
                "--rated-flow-l-s",
                "200",
                "--rated-head-m",
                "6",
                "--motor-kw",
                "22",
                "--design-life-years",
                "15",
                "--renewal-cost",
                "25000",
                "--installed-on",
                "2024-01-01",
                "--condition",
                "8",
            ]
        )
        == 0
    )
    pump = json.loads(capsys.readouterr().out)
    assert pump["code"] == "DP-CLI"
    assert main([*base, "pump", "attention", "--as-of", "2026-01-01"]) == 0
    attention = json.loads(capsys.readouterr().out)
    assert attention["pumps_checked"] >= 1


def test_station_readiness_uses_one_query(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    for code in ("DP-1", "DP-2", "DP-3"):
        pump = _pump(store, bridge_id, code=code)
        _run(store, int(pump["id"]))
    retired = _pump(store, bridge_id, code="DP-OLD")
    pumps.transition_pump(store, actor=ACTOR, pump_id=int(retired["id"]), status="replaced")
    statements: list[str] = []
    store.conn.set_trace_callback(statements.append)
    try:
        readiness = pumps.station_readiness(store, bridge_id, as_of="2026-06-01")
    finally:
        store.conn.set_trace_callback(None)
    selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert readiness["verdict"] == "ready"
    assert readiness["pumps_checked"] == 3
    assert len(selects) == 1
    statements.clear()
    store.conn.set_trace_callback(statements.append)
    try:
        fleet = pumps.fleet_station_readiness(store, as_of="2026-06-01")
    finally:
        store.conn.set_trace_callback(None)
    fleet_selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert fleet["bridges_checked"] == 1
    assert len(fleet_selects) == 2
