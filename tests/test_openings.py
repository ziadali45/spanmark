from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import openings
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, run_cli_fields


def _opening(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        opened_on="2026-01-01",
        vessel="MV Kestrel",
        direction="upstream",
        duration_minutes=12.0,
        delay_minutes=0.0,
        reason="scheduled",
        recorded_by="sam",
    )
    fields.update(overrides)
    return openings.record_opening(store, **fields)


def test_record_list_and_summarise_openings(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    _opening(store, bridge_id)
    _opening(
        store,
        bridge_id,
        opened_on="2026-01-02",
        vessel="MV Heron",
        direction="downstream",
        duration_minutes=18.0,
        delay_minutes=20.0,
        reason="emergency",
    )
    assert [row["vessel"] for row in openings.list_openings(store, bridge_id)] == [
        "MV Kestrel",
        "MV Heron",
    ]
    window = openings.list_openings(store, bridge_id, starts_on="2026-01-02", ends_on="2026-01-02")
    assert [row["vessel"] for row in window] == ["MV Heron"]
    summary = openings.opening_summary(store, bridge_id)
    assert summary["openings"] == 2
    assert summary["mean_duration_minutes"] == pytest.approx(15.0)
    assert summary["total_delay_minutes"] == pytest.approx(20.0)
    assert summary["delayed_openings"] == 1
    assert summary["by_reason"] == {"scheduled": 1, "emergency": 1}
    fleet = openings.fleet_opening_summary(store)
    assert fleet["bridges_opening"] == 1
    assert fleet["openings"] == 2
    assert fleet["total_delay_minutes"] == pytest.approx(20.0)
    facets = openings.delay_breakdown(store, bridge_id)["facets"]
    assert facets["direction:downstream"]["delay_minutes"] == pytest.approx(20.0)
    assert facets["reason:scheduled"]["mean_delay_minutes"] == pytest.approx(0.0)
    with pytest.raises(ValidationError):
        _opening(store, bridge_id, direction="sideways")


def test_opening_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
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
            "opening",
            "record",
            "1",
            opened_on="2026-01-01",
            vessel="MV Kestrel",
            direction="upstream",
            duration_minutes=12,
            delay_minutes=20,
            reason="scheduled",
            recorded_by="sam",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_fields(db, "opening", "summary", "1") == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["openings"] == 1
    assert summary["delayed_openings"] == 1
    assert run_cli_fields(db, "opening", "fleet") == 0
    assert json.loads(capsys.readouterr().out)["bridges_opening"] == 1
    assert run_cli_fields(db, "opening", "delay", "1") == 0
    facets = json.loads(capsys.readouterr().out)["facets"]
    assert facets["direction:upstream"]["delay_minutes"] == 20.0
