from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark.cli import main


@pytest.fixture()
def demo_db(tmp_path: Path) -> Path:
    db = tmp_path / "demo.db"
    assert main(["--db", str(db), "--actor", "alice", "demo", "seed"]) == 0
    return db


def _json(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> object:
    assert main(["--db", str(db), "--actor", "alice", "--json", *argv]) == 0
    return json.loads(capsys.readouterr().out)


def test_report_commands_on_demo(demo_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    summary = _json(demo_db, capsys, "report", "summary", "--as-of", "2026-03-01")
    assert isinstance(summary, dict)
    assert summary["total"] == 2
    health = _json(demo_db, capsys, "report", "health", "1")
    assert isinstance(health, dict)
    assert health["bridge_code"] == "DEMO-001"
    condition = _json(demo_db, capsys, "report", "condition")
    assert isinstance(condition, list)
    assert condition[0]["kind"] == "deck"


def test_planning_and_risk_commands_on_demo(
    demo_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    digest = _json(demo_db, capsys, "planning", "digest", "--as-of", "2026-03-01")
    assert isinstance(digest, dict)
    assert digest["attention_count"] == 0
    ranking = _json(demo_db, capsys, "risk", "ranking", "--as-of", "2026-03-01")
    assert isinstance(ranking, list)
    assert len(ranking) == 2
    value = _json(demo_db, capsys, "value", "network")
    assert isinstance(value, dict)
    assert value["bridges"] == 2


def test_register_commands_on_demo(demo_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    bridges = _json(demo_db, capsys, "bridge", "list")
    assert isinstance(bridges, list)
    assert [row["code"] for row in bridges] == ["DEMO-001", "DEMO-002"]
    defects = _json(demo_db, capsys, "defect", "list")
    assert isinstance(defects, list)
    assert defects[0]["category"] == "spall"
    budgets = _json(demo_db, capsys, "budget", "list", "--fiscal-year", "2026")
    assert isinstance(budgets, list)
    assert budgets[0]["allocated_cents"] == 50_000_000
    contractors = _json(demo_db, capsys, "contractor", "list")
    assert isinstance(contractors, list)
    assert contractors[0]["code"] == "DEMO-CON"


def test_csv_and_export_commands_on_demo(demo_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert main(["--db", str(demo_db), "csv", "bridges"]) == 0
    assert "DEMO-001" in capsys.readouterr().out
    assert main(["--db", str(demo_db), "csv", "defects"]) == 0
    assert "spall" in capsys.readouterr().out
    exported = _json(demo_db, capsys, "data", "export")
    assert isinstance(exported, dict)
    assert len(exported["bridges"]) == 2


def test_forecast_and_priority_commands_on_demo(
    demo_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    forecast = _json(demo_db, capsys, "forecast", "bridge", "1", "--years", "10")
    assert isinstance(forecast, dict)
    assert forecast["elements"] == 1
    ranked = _json(demo_db, capsys, "priority", "defects", "--as-of", "2026-03-01")
    assert isinstance(ranked, list)
    assert ranked[0]["severity"] == 2
    quality = _json(demo_db, capsys, "quality", "report", "--as-of", "2026-03-01")
    assert isinstance(quality, dict)
    assert quality["issue_count"] >= 1
