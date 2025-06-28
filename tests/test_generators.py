from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import generators
from spanmark.cli import main
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _generator(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        code="GEN-1",
        location="south plant room",
        fuel_type="diesel",
        rated_kw=250.0,
        tank_litres=1_000.0,
        design_life_years=20,
        renewal_cost_cents=8_000_000,
        installed_on="2021-03-01",
        condition=8,
    )
    fields.update(overrides)
    return generators.register_generator(store, **fields)


def _test_run(store: Store, generator_id: int, **overrides: Any) -> None:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        generator_id=generator_id,
        measured_on="2026-01-01",
        load_kw=150.0,
        fuel_litres=800.0,
        battery_voltage_v=26.0,
        run_hours=420.0,
        starts_failed=0,
        measured_by="sam",
    )
    fields.update(overrides)
    generators.record_test_run(store, **fields)


def test_register_record_list_and_retire_generator(store: Store) -> None:
    bridge = make_bridge(store)
    generator = _generator(store, int(bridge["id"]))
    _test_run(store, int(generator["id"]))
    listed = generators.list_generators(store, int(bridge["id"]))
    assert [row["code"] for row in listed] == ["GEN-1"]
    retired = generators.transition_generator(
        store, actor=ACTOR, generator_id=int(generator["id"]), status="replaced"
    )
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _generator(store, int(bridge["id"]), code="GEN-2", fuel_type="steam")


def test_generator_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    generator = _generator(store, int(bridge["id"]))
    generator_id = int(generator["id"])
    assert generators.generator_assessment(store, generator_id, as_of="2026-06-01")["state"] == (
        "no_test_run"
    )
    _test_run(store, generator_id, starts_failed=2)
    assert (
        generators.generator_assessment(store, generator_id, as_of="2026-06-01")["state"]
        == "failed_to_start"
    )
    _test_run(store, generator_id, measured_on="2026-02-01", fuel_litres=300.0)
    low = generators.generator_assessment(store, generator_id, as_of="2026-06-01")
    assert low["state"] == "fuel_low"
    assert low["fuel_share"] == pytest.approx(0.3)
    _test_run(store, generator_id, measured_on="2026-03-01", battery_voltage_v=21.0)
    assert (
        generators.generator_assessment(store, generator_id, as_of="2026-06-01")["state"]
        == "battery_low"
    )
    _test_run(store, generator_id, measured_on="2026-04-01", load_kw=50.0)
    assert (
        generators.generator_assessment(store, generator_id, as_of="2026-06-01")["state"]
        == "test_load_light"
    )
    _test_run(store, generator_id, measured_on="2026-05-01")
    assert generators.generator_assessment(store, generator_id, as_of="2026-06-01")["state"] == (
        "ready"
    )


def test_generator_attention_and_renewal(store: Store) -> None:
    bridge = make_bridge(store)
    old = _generator(store, int(bridge["id"]), code="GEN-1", installed_on="2000-01-01")
    sound = _generator(store, int(bridge["id"]), code="GEN-2")
    _test_run(store, int(old["id"]), fuel_litres=200.0)
    _test_run(store, int(sound["id"]))
    attention = generators.generator_attention(store, as_of="2026-06-01")
    assert attention["generators_checked"] == 2
    assert [row["code"] for row in attention["items"]] == ["GEN-1"]
    programme = generators.renewal_programme(store, as_of="2026-06-01", horizon_years=10)
    assert programme["generators_due"] >= 1


def test_generator_cli_round_trip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "generators.db"
    base = ["--db", str(db), "--actor", "alice", "--json"]
    assert main([*base, "demo", "seed"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "generator",
                "add",
                "1",
                "--code",
                "GEN-CLI",
                "--location",
                "north plant room",
                "--fuel-type",
                "diesel",
                "--rated-kw",
                "250",
                "--tank-litres",
                "1000",
                "--design-life-years",
                "20",
                "--renewal-cost",
                "80000",
                "--installed-on",
                "2024-01-01",
                "--condition",
                "8",
            ]
        )
        == 0
    )
    generator = json.loads(capsys.readouterr().out)
    assert generator["code"] == "GEN-CLI"
    assert main([*base, "generator", "attention", "--as-of", "2026-01-01"]) == 0
    attention = json.loads(capsys.readouterr().out)
    assert attention["generators_checked"] >= 1
