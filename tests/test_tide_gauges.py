from __future__ import annotations

from typing import Any

import pytest

from spanmark import tide_gauges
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
