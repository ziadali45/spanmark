from __future__ import annotations

from typing import Any

import pytest

from spanmark import navmarks
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _mark(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="NM-1",
        location="north pier nose",
        mark_type="pier_light",
        required_range_nm=5.0,
        lamp_watts=25.0,
        battery_capacity_ah=200.0,
        design_life_years=15,
        renewal_cost_cents=1_500_000,
        installed_on="2022-01-01",
        condition=8,
    )
    fields.update(overrides)
    return navmarks.register_mark(store, **fields)


def test_register_observe_list_and_retire_mark(store: Store) -> None:
    bridge = make_bridge(store)
    mark = _mark(store, int(bridge["id"]))
    reading = navmarks.record_observation(
        store,
        actor=ACTOR,
        unit_id=int(mark["id"]),
        measured_on="2025-12-01",
        visible_range_nm=5.5,
        battery_voltage_v=12.4,
        lamp_current_a=2.0,
        outage_hours=0.0,
        measured_by="sam",
    )
    assert reading["visible_range_nm"] == 5.5
    assert [row["code"] for row in navmarks.list_marks(store, int(bridge["id"]))] == ["NM-1"]
    retired = navmarks.transition_mark(
        store, actor=ACTOR, unit_id=int(mark["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _mark(store, int(bridge["id"]), code="NM-2", mark_type="lighthouse")
