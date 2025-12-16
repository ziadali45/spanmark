from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import components, navmarks, trends
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, run_cli_fields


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


def _observe(store: Store, unit_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        unit_id=unit_id,
        measured_on="2025-12-01",
        visible_range_nm=6.0,
        battery_voltage_v=12.5,
        lamp_current_a=2.0,
        outage_hours=0.0,
        measured_by="sam",
    )
    fields.update(overrides)
    return navmarks.record_observation(store, **fields)


def test_navmark_states_attention_and_programme(store: Store) -> None:
    bridge = make_bridge(store)
    sound = _mark(store, int(bridge["id"]))
    _observe(store, int(sound["id"]))
    assessed = navmarks.mark_assessment(store, int(sound["id"]), as_of="2026-01-01")
    assert assessed["state"] == "sound"
    assert assessed["range_margin_nm"] == pytest.approx(1.0)
    assert assessed["battery_autonomy_hours"] == pytest.approx(100.0)
    dark = _mark(store, int(bridge["id"]), code="NM-2")
    _observe(store, int(dark["id"]), lamp_current_a=0.0, visible_range_nm=0.0)
    short = _mark(store, int(bridge["id"]), code="NM-3")
    _observe(store, int(short["id"]), visible_range_nm=4.0)
    attention = navmarks.navmark_attention(store, as_of="2026-01-01")
    assert attention["marks_checked"] == 3
    assert [row["state"] for row in attention["items"]] == ["lamp_dark", "range_short"]
    programme = navmarks.renewal_programme(store, as_of="2026-01-01")
    assert programme["marks_due"] == 2
    assert programme["total_cents"] == 3_000_000


def test_navmark_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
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
            "navmark",
            "add",
            "1",
            code="NM-1",
            location="north pier nose",
            mark_type="pier_light",
            required_range_nm=5,
            lamp_watts=25,
            battery_capacity_ah=200,
            design_life_years=15,
            renewal_cost=15000,
            installed_on="2022-01-01",
            condition=8,
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_fields(
            db,
            "navmark",
            "reading",
            "1",
            measured_on="2025-12-01",
            visible_range_nm=4,
            battery_voltage_v=12.5,
            lamp_current_a=2,
            outage_hours=0,
            measured_by="sam",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_fields(db, "navmark", "assess", "1", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["state"] == "range_short"
    assert run_cli_fields(db, "navmark", "programme", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["marks_due"] == 1
    assert run_cli_fields(db, "component", "channel", "1", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "blocked"
    assert run_cli_fields(db, "component", "channels", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["blocked"] == ["BR-001"]


def test_navmark_feeds_attention_risk_cashflow_and_trend(store: Store) -> None:
    bridge = make_bridge(store)
    mark = _mark(store, int(bridge["id"]))
    for measured_on, voltage in (
        ("2025-01-01", 13.0),
        ("2025-07-01", 12.5),
        ("2026-01-01", 12.0),
    ):
        _observe(
            store,
            int(mark["id"]),
            measured_on=measured_on,
            battery_voltage_v=voltage,
            lamp_current_a=0.0,
            visible_range_nm=0.0,
        )
    attention = components.component_attention(store, as_of="2026-01-01")
    assert attention["navmarks_needing_attention"] == 1
    assert attention["bridges"][0]["navmarks"] == 1
    risk = components.bridge_component_risk(store, as_of="2026-01-01")
    assert risk["bridges"][0]["heaviest_state"] == "lamp_dark"
    assert risk["bridges"][0]["risk_score"] == 35
    cashflow = components.renewal_cashflow(store, as_of="2026-01-01")
    assert cashflow["navmarks_due"] == 1
    assert cashflow["by_year"]["2026"]["navmarks_cents"] == 1_500_000
    trend = trends.component_trend(store, "navmarks", int(mark["id"]))
    assert trend["slope_per_year"] == pytest.approx(-1.0, abs=0.05)
    assert trend["threshold"] == pytest.approx(11.8)


def test_channel_readiness_needs_lit_marks(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    assert components.channel_readiness(store, bridge_id, as_of="2026-01-01")["verdict"] == (
        "not_applicable"
    )
    mark = _mark(store, bridge_id)
    readiness = components.channel_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "unproven"
    assert readiness["unread_marks"] == ["NM-1"]
    _observe(store, int(mark["id"]), lamp_current_a=0.0, visible_range_nm=0.0)
    readiness = components.channel_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "blocked"
    assert readiness["dark_marks"] == [{"code": "NM-1", "state": "lamp_dark"}]
    _observe(store, int(mark["id"]), measured_on="2025-12-15")
    readiness = components.channel_readiness(store, bridge_id, as_of="2026-01-01")
    assert readiness["verdict"] == "ready"
    assert readiness["marks_checked"] == 1
    statements: list[str] = []
    store.conn.set_trace_callback(statements.append)
    try:
        fleet = components.fleet_channel_readiness(store, as_of="2026-01-01")
    finally:
        store.conn.set_trace_callback(None)
    selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert fleet["channels_checked"] == 1
    assert fleet["ready"] == ["BR-001"]
    assert fleet["blocked"] == []
    assert len(selects) == 3
