"""Dehumidification plant: humidity states, attention, renewal."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import dehumidification, trends
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _system(store: Store, bridge_id: int, code: str = "DH-1", **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "bridge_id": bridge_id,
        "code": code,
        "location": "box girder cell 3",
        "protected_space": "box_girder",
        "capacity_kg_day": 120.0,
        "target_rh_pct": 40.0,
        "design_life_years": 15,
        "renewal_cost_cents": 850_000,
        "installed_on": "2020-01-01",
        "condition": 8,
    }
    fields.update(overrides)
    return dehumidification.register_system(store, **fields)


def _climate(store: Store, system_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "system_id": system_id,
        "measured_on": "2026-01-20",
        "relative_humidity_pct": 35.0,
        "temperature_c": 12.0,
        "downtime_hours": 4.0,
        "measured_by": "ivy",
    }
    fields.update(overrides)
    return dehumidification.record_climate(store, **fields)


def test_register_climate_and_dry_assessment(store: Store) -> None:
    bridge = make_bridge(store)
    system = _system(store, int(bridge["id"]))
    before = dehumidification.system_assessment(store, int(system["id"]), as_of="2026-01-01")
    assert before["state"] == "no_reading"
    assert before["relative_humidity_pct"] is None
    _climate(store, int(system["id"]))
    assessed = dehumidification.system_assessment(store, int(system["id"]), as_of="2026-01-01")
    assert assessed["state"] == "dry"
    assert assessed["humidity_margin_pct"] == 5.0
    assert assessed["age_years"] == 6.0
    assert assessed["remaining_life_years"] == 9.0
    assert [row["code"] for row in dehumidification.list_systems(store, int(bridge["id"]))] == [
        "DH-1"
    ]


def test_humidity_outside_physical_range_is_refused(store: Store) -> None:
    bridge = make_bridge(store)
    system = _system(store, int(bridge["id"]))
    with pytest.raises(ValidationError, match="relative_humidity_pct"):
        _climate(store, int(system["id"]), relative_humidity_pct=101.0)


def test_attention_ranks_wettest_space_first(store: Store) -> None:
    bridge = make_bridge(store)
    wet = _system(store, int(bridge["id"]), "DH-WET")
    _climate(store, int(wet["id"]), relative_humidity_pct=65.0)
    damp = _system(store, int(bridge["id"]), "DH-DAMP")
    _climate(store, int(damp["id"]), relative_humidity_pct=45.0)
    idle = _system(store, int(bridge["id"]), "DH-IDLE")
    _climate(store, int(idle["id"]), downtime_hours=100.0)
    old = _system(
        store, int(bridge["id"]), "DH-OLD", installed_on="2005-01-01", design_life_years=15
    )
    _climate(store, int(old["id"]))
    attention = dehumidification.dehumidification_attention(store, as_of="2026-01-01")
    assert attention["systems_checked"] == 4
    assert [row["code"] for row in attention["items"]] == [
        "DH-WET",
        "DH-DAMP",
        "DH-IDLE",
        "DH-OLD",
    ]
    states = {row["code"]: row["state"] for row in attention["items"]}
    assert states == {
        "DH-WET": "corrosion_risk",
        "DH-DAMP": "above_target",
        "DH-IDLE": "plant_unreliable",
        "DH-OLD": "end_of_life",
    }


def test_renewal_programme_failed_now_and_life_due_later(store: Store) -> None:
    bridge = make_bridge(store)
    failed = _system(store, int(bridge["id"]), "DH-FAILED")
    _climate(store, int(failed["id"]), relative_humidity_pct=65.0)
    ageing = _system(
        store, int(bridge["id"]), "DH-AGEING", installed_on="2012-01-01", design_life_years=15
    )
    _climate(store, int(ageing["id"]))
    young = _system(store, int(bridge["id"]), "DH-YOUNG", installed_on="2024-01-01")
    _climate(store, int(young["id"]))
    programme = dehumidification.renewal_programme(store, as_of="2026-01-01", horizon_years=10)
    assert programme["systems_due"] == 2
    due = {row["code"]: row["renewal_due_on"] for row in programme["items"]}
    assert due == {"DH-FAILED": "2026-01-01", "DH-AGEING": "2027-01-01"}
    assert programme["total_cents"] == 1_700_000
    assert programme["by_year_cents"] == {"2026": 850_000, "2027": 850_000}


def test_retired_system_refuses_readings_and_assessment(store: Store) -> None:
    bridge = make_bridge(store)
    system = _system(store, int(bridge["id"]))
    dehumidification.transition_system(
        store, actor=ACTOR, system_id=int(system["id"]), status="replaced"
    )
    with pytest.raises(ValidationError):
        _climate(store, int(system["id"]))
    with pytest.raises(ValidationError, match="not in service"):
        dehumidification.system_assessment(store, int(system["id"]), as_of="2026-01-01")


def test_dehumidification_cli_round_trip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"

    def run(*argv: str) -> int:
        return main(["--db", str(db), "--actor", ACTOR, "--json", *argv])

    assert (
        run(
            "bridge",
            "add",
            "--code",
            "BR-001",
            "--name",
            "River",
            "--route",
            "R9",
            "--crossing",
            "River A",
            "--year-built",
            "1985",
            "--length-m",
            "120",
            "--width-m",
            "11",
            "--lanes",
            "2",
            "--owner",
            "County",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run(
            "dehumidification",
            "add",
            "1",
            "--code",
            "DH-1",
            "--location",
            "box girder cell 3",
            "--space",
            "box_girder",
            "--capacity-kg-day",
            "120",
            "--target-rh-pct",
            "40",
            "--design-life-years",
            "15",
            "--renewal-cost",
            "8500.00",
            "--installed-on",
            "2020-01-01",
            "--condition",
            "8",
        )
        == 0
    )
    created = json.loads(capsys.readouterr().out)
    assert created["renewal_cost_cents"] == 850_000
    assert (
        run(
            "dehumidification",
            "reading",
            "1",
            "--measured-on",
            "2026-01-20",
            "--measured-by",
            "ivy",
            "--relative-humidity-pct",
            "65",
            "--temperature-c",
            "12",
            "--downtime-hours",
            "4",
        )
        == 0
    )
    capsys.readouterr()
    assert run("dehumidification", "assess", "1", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["state"] == "corrosion_risk"
    assert run("dehumidification", "programme", "--as-of", "2026-01-01") == 0
    assert json.loads(capsys.readouterr().out)["systems_due"] == 1


def test_humidity_trend_projects_crossing_the_target(store: Store) -> None:
    bridge = make_bridge(store)
    system = _system(store, int(bridge["id"]))
    for measured_on, humidity in (
        ("2024-01-20", 30.0),
        ("2025-01-20", 33.0),
        ("2026-01-20", 36.0),
    ):
        _climate(
            store,
            int(system["id"]),
            measured_on=measured_on,
            relative_humidity_pct=humidity,
        )
    trend = trends.component_trend(store, "dehumidification", int(system["id"]))
    assert trend["threshold"] == pytest.approx(40.0)
    assert trend["slope_per_year"] == pytest.approx(3.0, abs=0.05)
    assert trend["state"] == "approaching"
    assert trend["crossing_on"] is not None
    assert trend["crossing_on"] > "2027-01-01"


def test_dew_point_and_condensation() -> None:
    # Saturated air: dew point equals temperature.
    assert dehumidification.dew_point_c(temperature_c=20.0, relative_humidity_pct=100.0) == 20.0
    # 20 C at 40 percent RH: dew point about 6 C.
    dew = dehumidification.dew_point_c(temperature_c=20.0, relative_humidity_pct=40.0)
    assert dew == pytest.approx(6.0, abs=0.3)
    result = dehumidification.condensation_assessment(
        air_temperature_c=20.0, relative_humidity_pct=40.0, steel_temperature_c=5.0
    )
    assert result["state"] == "condensing"
    dry = dehumidification.condensation_assessment(
        air_temperature_c=20.0, relative_humidity_pct=40.0, steel_temperature_c=15.0
    )
    assert dry["state"] == "dry"
