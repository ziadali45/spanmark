from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import components, machinery, trends
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, run_cli_fields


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


def _health(store: Store, unit_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "unit_id": unit_id,
        "measured_on": "2025-12-01",
        "current_a": 240.0,
        "vibration_mm_s": 3.2,
        "oil_temperature_c": 55.0,
        "operating_hours": 12_400.0,
        "measured_by": "sam",
    }
    fields.update(overrides)
    return machinery.record_health(store, **fields)


def test_sound_machinery_assessment_exact_values(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    _health(store, int(unit["id"]))
    assessed = machinery.unit_assessment(store, int(unit["id"]), as_of="2026-01-01")
    assert assessed["state"] == "sound"
    assert assessed["current_share"] == pytest.approx(0.75)
    assert assessed["current_margin"] == pytest.approx(0.15)
    assert assessed["vibration_mm_s"] == pytest.approx(3.2)
    assert assessed["operating_hours"] == pytest.approx(12_400.0)


def test_machinery_fault_states_and_attention(store: Store) -> None:
    bridge = make_bridge(store)
    overloaded = _unit(store, int(bridge["id"]))
    _health(store, int(overloaded["id"]), current_a=352.0)
    shaking = _unit(store, int(bridge["id"]), code="MD-2")
    _health(store, int(shaking["id"]), vibration_mm_s=9.0)
    hot = _unit(store, int(bridge["id"]), code="MD-3")
    _health(store, int(hot["id"]), oil_temperature_c=92.0)
    unread = _unit(store, int(bridge["id"]), code="MD-4")
    states = {
        unit["code"]: machinery.unit_assessment(store, int(unit["id"]), as_of="2026-01-01")["state"]
        for unit in (overloaded, shaking, hot, unread)
    }
    assert states == {
        "MD-1": "motor_overloaded",
        "MD-2": "vibration_alert",
        "MD-3": "oil_overheated",
        "MD-4": "no_reading",
    }
    attention = machinery.machinery_attention(store, as_of="2026-01-01")
    assert attention["units_checked"] == 4
    assert [row["code"] for row in attention["items"]] == ["MD-1", "MD-2", "MD-3"]


def test_machinery_renewal_programme_costs_failed_unit(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    _health(store, int(unit["id"]), current_a=352.0)
    programme = machinery.renewal_programme(store, as_of="2026-01-01", horizon_years=10)
    assert programme["units_due"] == 1
    assert programme["total_cents"] == 90_000_000


def test_machinery_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    assert (
        run_cli_fields(
            db,
            "bridge",
            "add",
            code="BR-001",
            name="River",
            route="R9",
            crossing="River A",
            year_built=1985,
            length_m=120,
            width_m=11,
            lanes=2,
            owner="County",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_fields(
            db,
            "machinery",
            "add",
            "1",
            code="MD-1",
            location="west tower machinery room",
            unit_type="main_drive",
            rated_torque_knm=2500,
            rated_power_kw=180,
            rated_current_a=320,
            design_life_years=30,
            renewal_cost=900000,
            installed_on="2020-01-01",
            condition=7,
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_fields(
            db,
            "machinery",
            "reading",
            "1",
            measured_on="2025-12-01",
            current_a=352,
            vibration_mm_s=3.2,
            oil_temperature_c=55,
            operating_hours=12400,
            measured_by="sam",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_fields(db, "machinery", "assess", "1", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["state"] == "motor_overloaded"
    assert run_cli_fields(db, "machinery", "programme", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["units_due"] == 1
    assert run_cli_fields(db, "machinery", "readiness", "1", "--as-of", "2026-01-01") == 0
    readiness = json.loads(capsys.readouterr().out)
    assert readiness["verdict"] == "blocked"
    assert readiness["blockers"] == [{"code": "MD-1", "state": "motor_overloaded"}]


def test_machinery_feeds_component_attention_risk_and_cashflow(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    _health(store, int(unit["id"]), current_a=352.0)
    attention = components.component_attention(store, as_of="2026-01-01")
    assert attention["machinery_needing_attention"] == 1
    assert attention["bridges"][0]["machinery"] == 1
    risk = components.bridge_component_risk(store, as_of="2026-01-01")
    assert risk["bridges"][0]["heaviest_state"] == "motor_overloaded"
    assert risk["bridges"][0]["risk_score"] == 35
    cashflow = components.renewal_cashflow(store, as_of="2026-01-01", horizon_years=10)
    assert cashflow["machinery_due"] == 1
    assert cashflow["by_year"]["2026"]["machinery_cents"] == 90_000_000


def test_machinery_vibration_trend_projects_alert(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    for measured_on, vibration in (
        ("2025-01-01", 3.1),
        ("2025-07-01", 4.1),
        ("2026-01-01", 5.1),
    ):
        _health(
            store,
            int(unit["id"]),
            measured_on=measured_on,
            vibration_mm_s=vibration,
        )
    trend = trends.component_trend(store, "machinery", int(unit["id"]))
    assert trend["register"] == "machinery"
    assert trend["slope_per_year"] == pytest.approx(2.0, abs=0.05)
    assert trend["threshold"] == pytest.approx(7.1)


def test_opening_readiness_blocked_unproven_and_ready(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    assert machinery.opening_readiness(store, bridge_id, as_of="2026-01-01")["verdict"] == (
        "no_units"
    )
    drive = _unit(store, bridge_id)
    readiness = machinery.opening_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "unproven"
    assert readiness["unknown"] == ["MD-1"]
    _health(store, int(drive["id"]), vibration_mm_s=9.0)
    readiness = machinery.opening_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "blocked"
    assert readiness["blockers"] == [{"code": "MD-1", "state": "vibration_alert"}]
    _health(store, int(drive["id"]), measured_on="2025-12-15")
    readiness = machinery.opening_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "ready"
    assert readiness["units_checked"] == 1
    assert readiness["warnings"] == []


def test_fleet_readiness_groups_bridges_by_verdict(store: Store) -> None:
    ready_bridge = make_bridge(store)
    drive = _unit(store, int(ready_bridge["id"]))
    _health(store, int(drive["id"]))
    blocked_bridge = make_bridge(store, code="BR-002")
    hot = _unit(store, int(blocked_bridge["id"]), code="MD-9")
    _health(store, int(hot["id"]), oil_temperature_c=95.0)
    make_bridge(store, code="BR-003")
    fleet = machinery.fleet_readiness(store, as_of="2026-01-01")
    assert fleet["bridges_checked"] == 2
    assert fleet["ready"] == 1
    assert fleet["blocked"] == ["BR-002"]
    assert fleet["unproven"] == []
    assert fleet["without_units"] == ["BR-003"]
