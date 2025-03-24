from __future__ import annotations

from typing import Any

import pytest

from spanmark import machinery
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _unit(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "bridge_id": bridge_id,
        "code": "MD-1",
        "location": "west tower machinery room",
        "unit_type": "main_drive",
        "rated_torque_knm": 2500.0,
        "rated_power_kw": 180.0,
        "rated_current_a": 320.0,
        "design_life_years": 30,
        "renewal_cost_cents": 90_000_000,
        "installed_on": "2020-01-01",
        "condition": 7,
    }
    fields.update(overrides)
    return machinery.register_unit(store, **fields)


def test_register_record_and_list_machinery(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    reading = machinery.record_health(
        store,
        actor=ACTOR,
        unit_id=int(unit["id"]),
        measured_on="2025-12-01",
        current_a=240.0,
        vibration_mm_s=3.2,
        oil_temperature_c=55.0,
        operating_hours=12_400.0,
        measured_by="sam",
    )
    assert reading["current_a"] == 240.0
    listed = machinery.list_units(store, int(bridge["id"]))
    assert [row["code"] for row in listed] == ["MD-1"]
    assert listed[0]["unit_type"] == "main_drive"
    assert listed[0]["status"] == "in_service"


def test_machinery_rejects_unknown_type_and_bad_reading(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError):
        _unit(store, int(bridge["id"]), unit_type="steam_engine")
    unit = _unit(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        machinery.record_health(
            store,
            actor=ACTOR,
            unit_id=int(unit["id"]),
            measured_on="2025-12-01",
            current_a=-1.0,
            vibration_mm_s=3.2,
            oil_temperature_c=55.0,
            operating_hours=10.0,
            measured_by="sam",
        )


def test_machinery_transition_retires_unit(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    retired = machinery.transition_unit(
        store, actor=ACTOR, unit_id=int(unit["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
