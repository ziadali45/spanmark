from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark.cli import HANDLERS, build_parser, main


def _run(db: Path, *argv: str) -> int:
    return main(["--db", str(db), "--actor", "alice", *argv])


def _run_fields(db: Path, *argv: str, **fields: object) -> int:
    flags: list[str] = []
    for field, value in fields.items():
        flags += ["--" + field.replace("_", "-"), str(value)]
    return _run(db, *argv, *flags)


_BRIDGE_FIELDS = {
    "code": "BR-001",
    "name": "River",
    "route": "R9",
    "crossing": "River A",
    "year_built": 1985,
    "length_m": 120,
    "width_m": 11,
    "lanes": 2,
    "owner": "County",
}


def test_cli_end_to_end_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    assert _run_fields(db, "--json", "bridge", "add", **_BRIDGE_FIELDS) == 0
    created = json.loads(capsys.readouterr().out)
    assert created["code"] == "BR-001"
    assert created["id"] == 1
    assert _run(db, "bridge", "list") == 0
    assert "code=BR-001" in capsys.readouterr().out
    assert _run(db, "report", "summary", "--as-of", "2026-03-01") == 0
    assert "total: 1" in capsys.readouterr().out


def test_cli_negative_answer_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    assert _run(db, "bridge", "show", "99") == 1
    assert "not_found" in capsys.readouterr().err


def test_cli_unusable_input_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    assert _run_fields(db, "bridge", "add", **{**_BRIDGE_FIELDS, "code": "bad code"}) == 2
    assert "validation_error" in capsys.readouterr().err


def test_cli_money_fractional_cents_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    assert (
        _run_fields(
            db, "budget", "create", fiscal_year=2026, category="emergency", allocated="10.001"
        )
        == 2
    )
    assert "fractional cents" in capsys.readouterr().err


def test_every_leaf_command_has_a_handler() -> None:
    parser = build_parser()
    leaves: set[str] = set()

    def walk(current: object) -> None:
        defaults = getattr(current, "_defaults", {})
        command_name = defaults.get("command")
        if isinstance(command_name, str):
            leaves.add(command_name)
        for action in getattr(current, "_actions", []):
            choices = getattr(action, "choices", None)
            if isinstance(choices, dict):
                for sub in choices.values():
                    walk(sub)

    walk(parser)
    assert leaves == set(HANDLERS)
    assert len(HANDLERS) >= 40


def test_factory_register_fields_are_explicit_data() -> None:
    from spanmark import pumps
    from spanmark.cli import _signature_fields

    assert not hasattr(pumps.register_pump, "__signature__")
    fields = _signature_fields(pumps.register_pump, {"renewal_cost_cents"})
    assert fields[:4] == ("actor", "bridge_id", "code", "location")
    assert "pump_type" in fields
    assert "renewal_cost_cents" not in fields
    reading_fields = _signature_fields(pumps.record_run, set())
    assert reading_fields[:3] == ("actor", "pump_id", "measured_on")
