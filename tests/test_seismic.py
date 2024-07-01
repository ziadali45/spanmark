"""Seismic devices: utilisation, remaining travel, attention."""

from __future__ import annotations

import pytest

from spanmark import seismic
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _device(store: Store, bridge_id: int, code: str = "SD1") -> int:
    row = seismic.register_device(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="pier 2 bearing line",
        device_type="viscous_damper",
        design_displacement_mm=250.0,
        force_capacity_kn=1800.0,
        gap_mm=20.0,
        installed_on="2019-05-01",
        condition=8,
    )
    return int(row["id"])


def _movement(store: Store, device_id: int, displacement_mm: float, force_kn: float) -> None:
    seismic.record_movement(
        store,
        actor=ACTOR,
        device_id=device_id,
        measured_on="2026-01-15",
        displacement_mm=displacement_mm,
        force_kn=force_kn,
        measured_by="sam",
    )


def test_unmeasured_device_reports_no_reading(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    assessed = seismic.device_assessment(store, _device(store, bridge_id))
    assert assessed["state"] == "no_reading"
    assert assessed["utilisation"] is None
    assert assessed["remaining_travel_mm"] is None
    assert assessed["bridge_code"] == "BR-001"


def test_within_gap_and_engaged_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    quiet = _device(store, bridge_id, code="SD1")
    _movement(store, quiet, 10.0, 100.0)
    assert seismic.device_assessment(store, quiet)["state"] == "within_gap"
    working = _device(store, bridge_id, code="SD2")
    _movement(store, working, -100.0, 900.0)
    assessed = seismic.device_assessment(store, working)
    assert assessed["state"] == "engaged"
    # Displacement governs: 100 of 250 mm is 0.4, force is 0.5.
    assert assessed["utilisation"] == 0.5
    assert assessed["remaining_travel_mm"] == 150.0


def test_high_utilisation_and_over_capacity(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    high = _device(store, bridge_id, code="SD1")
    _movement(store, high, 200.0, 1200.0)
    assessed = seismic.device_assessment(store, high)
    assert assessed["state"] == "high_utilisation"
    assert assessed["utilisation"] == 0.8
    over = _device(store, bridge_id, code="SD2")
    _movement(store, over, 100.0, 1980.0)
    assessed = seismic.device_assessment(store, over)
    assert assessed["state"] == "over_capacity"
    assert assessed["utilisation"] == 1.1


def test_attention_ranks_worst_utilisation_first(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    high = _device(store, bridge_id, code="SD1")
    _movement(store, high, 225.0, 1200.0)
    over = _device(store, bridge_id, code="SD2")
    _movement(store, over, 300.0, 1200.0)
    quiet = _device(store, bridge_id, code="SD3")
    _movement(store, quiet, 10.0, 100.0)
    attention = seismic.seismic_attention(store)
    assert attention["devices_checked"] == 3
    assert [row["device_id"] for row in attention["items"]] == [over, high]


def test_duplicate_code_bad_type_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    device_id = _device(store, bridge_id)
    with pytest.raises(ConflictError, match="seismic device code SD1 already exists"):
        _device(store, bridge_id)
    with pytest.raises(ValidationError, match="device_type must be one of"):
        seismic.register_device(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code="SD2",
            location="abutment",
            device_type="spring",
            design_displacement_mm=100.0,
            force_capacity_kn=500.0,
            gap_mm=10.0,
            installed_on="2020-01-01",
            condition=8,
        )
    with pytest.raises(ValidationError, match="force_kn must be between"):
        _movement(store, device_id, 10.0, -5.0)
    seismic.transition_device(store, actor=ACTOR, device_id=device_id, status="replaced")
    assert seismic.seismic_attention(store)["devices_checked"] == 0
    with pytest.raises(ValidationError, match="seismic device is replaced, not in service"):
        _movement(store, device_id, 10.0, 100.0)
    with pytest.raises(ValidationError, match="seismic device is not in service"):
        seismic.device_assessment(store, device_id)
    assert [row["code"] for row in seismic.list_devices(store, bridge_id)] == ["SD1"]
