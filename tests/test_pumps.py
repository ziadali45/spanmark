from __future__ import annotations

from typing import Any

import pytest

from spanmark import pumps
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
    retired = pumps.transition_pump(
        store, actor=ACTOR, pump_id=int(pump["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _pump(store, int(bridge["id"]), code="DP-2", pump_type="bucket")
