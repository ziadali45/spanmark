from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import barrier_machines
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _machine(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="BM-1",
        location="south approach",
        drive_type="electric",
        boom_length_m=6.0,
        design_life_years=20,
        renewal_cost_cents=2_000_000,
        installed_on="2021-07-01",
        condition=8,
    )
    fields.update(overrides)
    return barrier_machines.register_machine(store, **fields)


def _cycle(store: Store, machine_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        machine_id=machine_id,
        measured_on="2026-01-01",
        cycle_seconds=6.0,
        motor_current_a=4.0,
        skirt_damage_pct=5.0,
        faults=0,
        measured_by="sam",
    )
    fields.update(overrides)
    barrier_machines.record_cycle(store, **fields)


def test_register_record_list_and_retire_machine(store: Store) -> None:
    bridge = make_bridge(store)
    machine = _machine(store, int(bridge["id"]))
    _cycle(store, int(machine["id"]))
    listed = barrier_machines.list_machines(store, int(bridge["id"]))
    assert [row["code"] for row in listed] == ["BM-1"]
    retired = barrier_machines.transition_machine(
        store, actor=ACTOR, machine_id=int(machine["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _machine(store, int(bridge["id"]), code="BM-2", drive_type="hand_crank")


def test_machine_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    machine = _machine(store, int(bridge["id"]))
    machine_id = int(machine["id"])
    assessed = barrier_machines.machine_assessment(store, machine_id, as_of="2026-06-01")
    assert assessed["state"] == "no_cycle_recorded"
    _cycle(store, machine_id, faults=2)
    assessed = barrier_machines.machine_assessment(store, machine_id, as_of="2026-06-01")
    assert assessed["state"] == "cycle_faults"
    _cycle(store, machine_id, measured_on="2026-02-01", cycle_seconds=16.0)
    slow = barrier_machines.machine_assessment(store, machine_id, as_of="2026-06-01")
    assert slow["state"] == "cycle_slow"
    assert slow["cycle_margin"] == pytest.approx(-4.0)
    _cycle(store, machine_id, measured_on="2026-03-01", skirt_damage_pct=40.0)
    assessed = barrier_machines.machine_assessment(store, machine_id, as_of="2026-06-01")
    assert assessed["state"] == "skirt_damaged"
    _cycle(store, machine_id, measured_on="2026-04-01")
    assessed = barrier_machines.machine_assessment(store, machine_id, as_of="2026-06-01")
    assert assessed["state"] == "sound"


def test_barrier_attention_and_renewal(store: Store) -> None:
    bridge = make_bridge(store)
    old = _machine(store, int(bridge["id"]), code="BM-1", installed_on="2000-01-01")
    sound = _machine(store, int(bridge["id"]), code="BM-2")
    _cycle(store, int(old["id"]), faults=3)
    _cycle(store, int(sound["id"]))
    attention = barrier_machines.barrier_attention(store, as_of="2026-06-01")
    assert attention["machines_checked"] == 2
    assert [row["code"] for row in attention["items"]] == ["BM-1"]
    programme = barrier_machines.renewal_programme(store, as_of="2026-06-01", horizon_years=10)
    assert programme["machines_due"] >= 1


def test_barrier_machine_cli_round_trip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "barrier.db"
    base = ["--db", str(db), "--actor", "alice", "--json"]
    assert main([*base, "demo", "seed"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "barrier-machine",
                "add",
                "1",
                "--code",
                "BM-CLI",
                "--location",
                "north approach",
                "--drive-type",
                "hydraulic",
                "--boom-length-m",
                "6",
                "--design-life-years",
                "20",
                "--renewal-cost",
                "20000",
                "--installed-on",
                "2024-01-01",
                "--condition",
                "8",
            ]
        )
        == 0
    )
    machine = json.loads(capsys.readouterr().out)
    assert machine["code"] == "BM-CLI"
    assert main([*base, "barrier-machine", "attention", "--as-of", "2026-01-01"]) == 0
    attention = json.loads(capsys.readouterr().out)
    assert attention["machines_checked"] >= 1
