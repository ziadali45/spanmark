"""Deck lighting: lux surveys, uniformity, outages, relamp programme."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import lighting, trends
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _unit(store: Store, bridge_id: int, code: str = "L-1", **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "bridge_id": bridge_id,
        "code": code,
        "location": "northbound carriageway",
        "lamp_type": "led",
        "column_height_m": 10.0,
        "wattage_w": 120,
        "required_lux": 20.0,
        "design_life_years": 15,
        "relamp_cost_cents": 45_000,
        "installed_on": "2018-06-01",
        "condition": 7,
    }
    fields.update(overrides)
    return lighting.register_unit(store, **fields)


def _survey(store: Store, unit_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "unit_id": unit_id,
        "measured_on": "2026-01-20",
        "average_lux": 24.0,
        "minimum_lux": 14.0,
        "outages": 0,
        "measured_by": "ivy",
    }
    fields.update(overrides)
    return lighting.record_survey(store, **fields)


def test_register_survey_and_acceptable_assessment(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    assert lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")["state"] == (
        "no_reading"
    )
    _survey(store, int(unit["id"]))
    assessed = lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")
    assert assessed["state"] == "acceptable"
    assert assessed["uniformity"] == pytest.approx(14.0 / 24.0, abs=0.001)
    assert assessed["lux_margin"] == pytest.approx(4.0)
    assert [row["code"] for row in lighting.list_units(store, int(bridge["id"]))] == ["L-1"]


def test_minimum_above_average_is_refused(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    with pytest.raises(ValidationError, match="minimum_lux"):
        _survey(store, int(unit["id"]), average_lux=10.0, minimum_lux=12.0)


def test_outage_under_lit_and_uneven_states(store: Store) -> None:
    bridge = make_bridge(store)
    dark = _unit(store, int(bridge["id"]), "L-DARK")
    _survey(store, int(dark["id"]), outages=2)
    dim = _unit(store, int(bridge["id"]), "L-DIM")
    _survey(store, int(dim["id"]), average_lux=15.0, minimum_lux=10.0)
    patchy = _unit(store, int(bridge["id"]), "L-PATCHY")
    _survey(store, int(patchy["id"]), average_lux=30.0, minimum_lux=6.0)
    attention = lighting.lighting_attention(store, as_of="2026-03-01")
    assert attention["units_checked"] == 3
    states = {row["code"]: row["state"] for row in attention["items"]}
    assert states == {
        "L-DARK": "lamp_outage",
        "L-DIM": "under_lit",
        "L-PATCHY": "uneven_lighting",
    }
    # Worst lux margin first: the dim unit leads the list.
    assert attention["items"][0]["code"] == "L-DIM"


def test_relamp_programme_failed_now_and_life_due_later(store: Store) -> None:
    bridge = make_bridge(store)
    failed = _unit(store, int(bridge["id"]), "L-FAILED")
    _survey(store, int(failed["id"]), average_lux=12.0, minimum_lux=8.0)
    ageing = _unit(
        store, int(bridge["id"]), "L-AGEING", installed_on="2014-06-01", design_life_years=15
    )
    _survey(store, int(ageing["id"]))
    young = _unit(store, int(bridge["id"]), "L-YOUNG", installed_on="2024-06-01")
    _survey(store, int(young["id"]))
    programme = lighting.relamp_programme(store, as_of="2026-03-01", horizon_years=10)
    assert programme["units_due"] == 2
    due = {row["code"]: row["relamp_due_on"] for row in programme["items"]}
    assert due["L-FAILED"] == "2026-03-01"
    assert due["L-AGEING"] == "2029-06-01"
    assert programme["total_cents"] == 90_000
    assert programme["by_year_cents"] == {"2026": 45_000, "2029": 45_000}


def test_retired_unit_refuses_surveys(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    lighting.transition_unit(store, actor=ACTOR, unit_id=int(unit["id"]), status="replaced")
    with pytest.raises(ValidationError):
        _survey(store, int(unit["id"]))
    with pytest.raises(ValidationError, match="not in service"):
        lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")


def test_lighting_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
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
            "lighting",
            "add",
            "1",
            "--code",
            "L-1",
            "--location",
            "deck",
            "--type",
            "led",
            "--column-height-m",
            "10",
            "--wattage-w",
            "120",
            "--required-lux",
            "20",
            "--design-life-years",
            "15",
            "--relamp-cost",
            "450.00",
            "--installed-on",
            "2018-06-01",
            "--condition",
            "7",
        )
        == 0
    )
    created = json.loads(capsys.readouterr().out)
    assert created["relamp_cost_cents"] == 45_000
    assert (
        run(
            "lighting",
            "reading",
            "1",
            "--measured-on",
            "2026-01-20",
            "--measured-by",
            "ivy",
            "--average-lux",
            "15",
            "--minimum-lux",
            "9",
            "--outages",
            "0",
        )
        == 0
    )
    capsys.readouterr()
    assert run("lighting", "assess", "1", "--as-of", "2026-03-01") == 0
    assert json.loads(capsys.readouterr().out)["state"] == "under_lit"
    assert run("lighting", "programme", "--as-of", "2026-03-01") == 0
    assert json.loads(capsys.readouterr().out)["units_due"] == 1


def test_lighting_trend_projects_dimming_to_required_lux(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    for measured_on, average in (
        ("2024-01-20", 28.0),
        ("2025-01-20", 26.0),
        ("2026-01-20", 24.0),
    ):
        _survey(
            store,
            int(unit["id"]),
            measured_on=measured_on,
            average_lux=average,
            minimum_lux=average / 2,
        )
    trend = trends.component_trend(store, "lighting", int(unit["id"]))
    assert trend["threshold"] == pytest.approx(20.0)
    assert trend["slope_per_year"] == pytest.approx(-2.0, abs=0.05)
    assert trend["state"] == "approaching"
    assert trend["crossing_on"] is not None
    assert trend["crossing_on"] > "2027-01-01"


def test_survey_statistics_uniformity() -> None:
    even = lighting.survey_statistics([22.0, 24.0, 21.0, 23.0], 20.0)
    assert even["average_lux"] == 22.5
    assert even["uniformity"] == pytest.approx(21.0 / 22.5, abs=0.001)
    assert even["state"] == "acceptable"
    patchy = lighting.survey_statistics([40.0, 42.0, 8.0, 38.0], 20.0)
    assert patchy["average_lux"] == 32.0
    assert patchy["dark_points"] == 1
    assert patchy["state"] == "uneven_lighting"
    dim = lighting.survey_statistics([10.0, 12.0], 20.0)
    assert dim["state"] == "under_lit"


def test_annual_energy_with_dimming() -> None:
    full = lighting.annual_energy_kwh(
        lamp_count=100, lamp_watts=100.0, burning_hours_per_year=4000.0
    )
    assert full == 40_000.0
    dimmed = lighting.annual_energy_kwh(
        lamp_count=100, lamp_watts=100.0, burning_hours_per_year=4000.0, dimming_share=0.5
    )
    assert dimmed == 30_000.0
