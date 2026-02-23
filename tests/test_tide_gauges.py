from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import tide_gauges
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _gauge(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="TG-1",
        location="south pier stilling well",
        gauge_type="pressure",
        datum_offset_m=0.35,
        alert_level_m=4.5,
        design_life_years=12,
        renewal_cost_cents=900_000,
        installed_on="2023-01-01",
        condition=8,
    )
    fields.update(overrides)
    return tide_gauges.register_gauge(store, **fields)


def test_register_record_list_and_retire_gauge(store: Store) -> None:
    bridge = make_bridge(store)
    gauge = _gauge(store, int(bridge["id"]))
    reading = tide_gauges.record_level(
        store,
        actor=ACTOR,
        gauge_id=int(gauge["id"]),
        measured_on="2026-01-01",
        water_level_m=3.2,
        rate_of_rise_m_h=0.2,
        battery_voltage_v=12.6,
        signal_pct=88.0,
        measured_by="sam",
    )
    assert reading["water_level_m"] == pytest.approx(3.2)
    assert [row["code"] for row in tide_gauges.list_gauges(store, int(bridge["id"]))] == ["TG-1"]
    retired = tide_gauges.transition_gauge(
        store, actor=ACTOR, gauge_id=int(gauge["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _gauge(store, int(bridge["id"]), code="TG-2", gauge_type="bucket")


def _level(store: Store, gauge_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        gauge_id=gauge_id,
        measured_on="2026-01-01",
        water_level_m=3.2,
        rate_of_rise_m_h=0.2,
        battery_voltage_v=12.6,
        signal_pct=88.0,
        measured_by="sam",
    )
    fields.update(overrides)
    tide_gauges.record_level(store, **fields)


def test_gauge_assessment_states_and_attention(store: Store) -> None:
    bridge = make_bridge(store)
    gauge = _gauge(store, int(bridge["id"]))
    gauge_id = int(gauge["id"])
    early = tide_gauges.gauge_assessment(store, gauge_id, as_of="2026-01-02")
    assert early["state"] == "no_reading"
    _level(store, gauge_id)
    sound = tide_gauges.gauge_assessment(store, gauge_id, as_of="2026-01-02")
    assert sound["state"] == "sound"
    assert sound["level_margin_m"] == pytest.approx(1.3)
    assert sound["hours_to_alert"] == pytest.approx(6.5)
    _level(store, gauge_id, measured_on="2026-01-03", water_level_m=4.6)
    assert (
        tide_gauges.gauge_assessment(store, gauge_id, as_of="2026-01-04")["state"]
        == "alert_level_reached"
    )
    attention = tide_gauges.tide_attention(store, as_of="2026-01-04")
    assert attention["gauges_checked"] == 1
    assert [item["code"] for item in attention["items"]] == ["TG-1"]
    flood = tide_gauges.flood_readiness(store, int(bridge["id"]), as_of="2026-01-04")
    assert flood["verdict"] == "flood_alert"
    assert flood["alerting"] == ["TG-1"]
    fleet = tide_gauges.fleet_flood_readiness(store, as_of="2026-01-04")
    assert fleet["bridges_checked"] == 1
    assert len(fleet["flood_alert"]) == 1
    programme = tide_gauges.renewal_programme(store, as_of="2026-01-04", horizon_years=10)
    assert programme["gauges_due"] == 1


def test_tide_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "tide.db"
    base = ["--db", str(db), "--actor", "alice", "--json"]
    assert main([*base, "demo", "seed"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "tide",
                "add",
                "1",
                "--code",
                "TG-CLI",
                "--location",
                "north pier",
                "--gauge-type",
                "radar",
                "--datum-offset-m",
                "0.1",
                "--alert-level-m",
                "5.0",
                "--design-life-years",
                "10",
                "--renewal-cost",
                "9000",
                "--installed-on",
                "2024-01-01",
                "--condition",
                "8",
            ]
        )
        == 0
    )
    gauge = json.loads(capsys.readouterr().out)
    assert gauge["code"] == "TG-CLI"
    assert main([*base, "tide", "attention", "--as-of", "2026-01-01"]) == 0
    attention = json.loads(capsys.readouterr().out)
    assert attention["gauges_checked"] >= 1


def test_flood_readiness_uses_one_query(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    for code in ("TG-1", "TG-2", "TG-3"):
        gauge = _gauge(store, bridge_id, code=code)
        _level(store, int(gauge["id"]))
    statements: list[str] = []
    store.conn.set_trace_callback(statements.append)
    try:
        flood = tide_gauges.flood_readiness(store, bridge_id, as_of="2026-01-04")
    finally:
        store.conn.set_trace_callback(None)
    selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert flood["verdict"] == "clear"
    assert flood["gauges_checked"] == 3
    assert len(selects) == 1
    statements.clear()
    store.conn.set_trace_callback(statements.append)
    try:
        fleet = tide_gauges.fleet_flood_readiness(store, as_of="2026-01-04")
    finally:
        store.conn.set_trace_callback(None)
    fleet_selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert fleet["bridges_checked"] == 1
    assert len(fleet_selects) == 2
