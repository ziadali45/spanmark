from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import signals
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _signal(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="SIG-1",
        location="south approach",
        signal_type="span",
        aspects=3,
        design_life_years=15,
        renewal_cost_cents=3_000_000,
        installed_on="2022-04-01",
        condition=8,
    )
    fields.update(overrides)
    return signals.register_signal(store, **fields)


def _inspect(store: Store, signal_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        signal_id=signal_id,
        measured_on="2026-01-01",
        lamp_failures=0,
        conflict_faults=0,
        battery_voltage_v=26.0,
        uptime_pct=99.9,
        measured_by="sam",
    )
    fields.update(overrides)
    signals.record_inspection(store, **fields)


def test_register_record_list_and_retire_signal(store: Store) -> None:
    bridge = make_bridge(store)
    signal = _signal(store, int(bridge["id"]))
    _inspect(store, int(signal["id"]))
    assert [row["code"] for row in signals.list_signals(store, int(bridge["id"]))] == ["SIG-1"]
    retired = signals.transition_signal(
        store, actor=ACTOR, signal_id=int(signal["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _signal(store, int(bridge["id"]), code="SIG-2", signal_type="flag")


def test_signal_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    signal = _signal(store, int(bridge["id"]))
    signal_id = int(signal["id"])
    assert signals.signal_assessment(store, signal_id, as_of="2026-06-01")["state"] == (
        "no_inspection"
    )
    _inspect(store, signal_id, conflict_faults=1)
    assert signals.signal_assessment(store, signal_id, as_of="2026-06-01")["state"] == (
        "conflict_fault"
    )
    _inspect(store, signal_id, measured_on="2026-02-01", uptime_pct=95.0)
    dark = signals.signal_assessment(store, signal_id, as_of="2026-06-01")
    assert dark["state"] == "uptime_low"
    assert dark["uptime_margin"] == pytest.approx(-4.0)
    _inspect(store, signal_id, measured_on="2026-03-01", lamp_failures=6)
    assert signals.signal_assessment(store, signal_id, as_of="2026-06-01")["state"] == (
        "lamp_failures_high"
    )
    _inspect(store, signal_id, measured_on="2026-04-01", battery_voltage_v=20.0)
    assert signals.signal_assessment(store, signal_id, as_of="2026-06-01")["state"] == (
        "battery_low"
    )
    _inspect(store, signal_id, measured_on="2026-05-01")
    assert signals.signal_assessment(store, signal_id, as_of="2026-06-01")["state"] == "sound"


def test_signal_attention_and_renewal(store: Store) -> None:
    bridge = make_bridge(store)
    old = _signal(store, int(bridge["id"]), code="SIG-1", installed_on="2005-01-01")
    sound = _signal(store, int(bridge["id"]), code="SIG-2")
    _inspect(store, int(old["id"]), conflict_faults=2)
    _inspect(store, int(sound["id"]))
    attention = signals.signal_attention(store, as_of="2026-06-01")
    assert attention["signals_checked"] == 2
    assert [row["code"] for row in attention["items"]] == ["SIG-1"]
    programme = signals.renewal_programme(store, as_of="2026-06-01", horizon_years=10)
    assert programme["signals_due"] >= 1


def test_signal_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "signals.db"
    base = ["--db", str(db), "--actor", "alice", "--json"]
    assert main([*base, "demo", "seed"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "signal",
                "add",
                "1",
                "--code",
                "SIG-CLI",
                "--location",
                "north approach",
                "--signal-type",
                "span",
                "--aspects",
                "3",
                "--design-life-years",
                "15",
                "--renewal-cost",
                "30000",
                "--installed-on",
                "2024-01-01",
                "--condition",
                "8",
            ]
        )
        == 0
    )
    signal = json.loads(capsys.readouterr().out)
    assert signal["code"] == "SIG-CLI"
    assert main([*base, "signal", "attention", "--as-of", "2026-01-01"]) == 0
    attention = json.loads(capsys.readouterr().out)
    assert attention["signals_checked"] >= 1
