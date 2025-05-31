from __future__ import annotations

from typing import Any

import pytest

from spanmark import signals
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
