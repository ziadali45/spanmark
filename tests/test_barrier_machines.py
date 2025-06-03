from __future__ import annotations

from typing import Any

import pytest

from spanmark import barrier_machines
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
