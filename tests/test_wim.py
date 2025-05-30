from __future__ import annotations

from typing import Any

import pytest

from spanmark import wim
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _station(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="WIM-1",
        location="north approach lane 1",
        sensor_type="quartz",
        lanes=2,
        design_life_years=10,
        renewal_cost_cents=4_000_000,
        installed_on="2023-09-01",
        condition=8,
    )
    fields.update(overrides)
    return wim.register_station(store, **fields)


def _survey(store: Store, station_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        station_id=station_id,
        measured_on="2026-01-01",
        vehicles_per_day=18_000,
        overloaded_share=0.02,
        calibration_error_pct=4.0,
        uptime_pct=97.0,
        measured_by="sam",
    )
    fields.update(overrides)
    wim.record_survey(store, **fields)


def test_register_record_list_and_retire_station(store: Store) -> None:
    bridge = make_bridge(store)
    station = _station(store, int(bridge["id"]))
    _survey(store, int(station["id"]))
    assert [row["code"] for row in wim.list_stations(store, int(bridge["id"]))] == ["WIM-1"]
    retired = wim.transition_station(
        store, actor=ACTOR, station_id=int(station["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _station(store, int(bridge["id"]), code="WIM-2", sensor_type="guesswork")


def test_station_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    station = _station(store, int(bridge["id"]))
    station_id = int(station["id"])
    assert wim.station_assessment(store, station_id, as_of="2026-06-01")["state"] == "no_survey"
    _survey(store, station_id, calibration_error_pct=14.0)
    drift = wim.station_assessment(store, station_id, as_of="2026-06-01")
    assert drift["state"] == "calibration_drift"
    assert drift["error_margin"] == pytest.approx(-4.0)
    _survey(store, station_id, measured_on="2026-02-01", uptime_pct=80.0)
    assert wim.station_assessment(store, station_id, as_of="2026-06-01")["state"] == "uptime_low"
    _survey(store, station_id, measured_on="2026-03-01", overloaded_share=0.09)
    high = wim.station_assessment(store, station_id, as_of="2026-06-01")
    assert high["state"] == "overloading_high"
    assert high["overloaded_per_day"] == 1620
    _survey(store, station_id, measured_on="2026-04-01")
    assert wim.station_assessment(store, station_id, as_of="2026-06-01")["state"] == "sound"


def test_wim_attention_and_renewal(store: Store) -> None:
    bridge = make_bridge(store)
    old = _station(store, int(bridge["id"]), code="WIM-1", installed_on="2010-01-01")
    sound = _station(store, int(bridge["id"]), code="WIM-2")
    _survey(store, int(old["id"]), calibration_error_pct=15.0)
    _survey(store, int(sound["id"]))
    attention = wim.wim_attention(store, as_of="2026-06-01")
    assert attention["stations_checked"] == 2
    assert [row["code"] for row in attention["items"]] == ["WIM-1"]
    programme = wim.renewal_programme(store, as_of="2026-06-01", horizon_years=10)
    assert programme["stations_due"] >= 1
