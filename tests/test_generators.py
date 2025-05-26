from __future__ import annotations

from typing import Any

import pytest

from spanmark import generators
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _generator(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="GEN-1",
        location="south plant room",
        fuel_type="diesel",
        rated_kw=250.0,
        tank_litres=1_000.0,
        design_life_years=20,
        renewal_cost_cents=8_000_000,
        installed_on="2021-03-01",
        condition=8,
    )
    fields.update(overrides)
    return generators.register_generator(store, **fields)


def _test_run(store: Store, generator_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        generator_id=generator_id,
        measured_on="2026-01-01",
        load_kw=150.0,
        fuel_litres=800.0,
        battery_voltage_v=26.0,
        run_hours=420.0,
        starts_failed=0,
        measured_by="sam",
    )
    fields.update(overrides)
    generators.record_test_run(store, **fields)


def test_register_record_list_and_retire_generator(store: Store) -> None:
    bridge = make_bridge(store)
    generator = _generator(store, int(bridge["id"]))
    _test_run(store, int(generator["id"]))
    listed = generators.list_generators(store, int(bridge["id"]))
    assert [row["code"] for row in listed] == ["GEN-1"]
    retired = generators.transition_generator(
        store, actor=ACTOR, generator_id=int(generator["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _generator(store, int(bridge["id"]), code="GEN-2", fuel_type="steam")
