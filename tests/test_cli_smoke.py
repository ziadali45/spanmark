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


def test_data_import_backup_and_structure_commands(
    demo_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    document = {
        "bridges": [
            {
                "code": "IMP-001",
                "name": "Imported Crossing",
                "route": "R7",
                "crossing": "River B",
                "year_built": 2001,
                "length_m": 80.0,
                "width_m": 10.0,
                "lanes": 2,
                "owner": "County",
            }
        ]
    }
    import_path = tmp_path / "bridges.json"
    import_path.write_text(json.dumps(document), encoding="utf-8")
    imported = _json(demo_db, capsys, "data", "import-bridges", str(import_path))
    assert isinstance(imported, dict)
    assert imported["imported_bridges"] == 1
    assert imported["state"] == "bridges_imported"

    structure = {
        "bridge_code": "IMP-001",
        "spans": [
            {
                "number": 1,
                "length_m": 80.0,
                "structure_type": "beam",
                "material": "steel",
                "clearance_m": 5.5,
                "elements": [
                    {
                        "kind": "deck",
                        "quantity": 100.0,
                        "unit": "m2",
                        "cs1": 70.0,
                        "cs2": 20.0,
                        "cs3": 8.0,
                        "cs4": 2.0,
                    }
                ],
            }
        ],
    }
    structure_path = tmp_path / "structure.json"
    structure_path.write_text(json.dumps(structure), encoding="utf-8")
    built = _json(demo_db, capsys, "data", "import-structure", str(structure_path))
    assert isinstance(built, dict)
    assert built["spans"] == 1
    assert built["elements"] == 1
    assert built["state"] == "structure_imported"

    backup_path = tmp_path / "backup.db"
    backed_up = _json(demo_db, capsys, "data", "backup", str(backup_path))
    assert isinstance(backed_up, dict)
    assert backed_up["state"] == "backup_written"
    assert backup_path.exists()


def test_csv_import_command(
    demo_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    csv_path = tmp_path / "bridges.csv"
    csv_path.write_text(
        "code,name,route,crossing,year_built,length_m,width_m,lanes,owner\n"
        "CSV-001,Csv Crossing,R8,River C,1999,60.0,9.0,2,County\n",
        encoding="utf-8",
    )
    imported = _json(demo_db, capsys, "csv", "import-bridges", str(csv_path))
    assert isinstance(imported, dict)
    assert imported["imported_bridges"] == 1
    assert imported["state"] == "bridges_imported"
    argv = ["--db", str(demo_db), "--actor", "alice", "csv", "import-bridges"]
    missing = main([*argv, str(tmp_path / "no.csv")])
    assert missing != 0


def test_rating_closure_permit_commands(demo_db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    current = _json(demo_db, capsys, "rating", "current", "1", "--as-of", "2026-03-01")
    assert isinstance(current, dict)
    recorded = _json(
        demo_db,
        capsys,
        "rating",
        "record",
        "1",
        "--method",
        "lrfd",
        "--inventory-t",
        "32",
        "--operating-t",
        "40",
        "--engineer",
        "sam",
        "--effective-on",
        "2026-03-01",
        "--expires-on",
        "2028-03-01",
    )
    assert isinstance(recorded, dict)
    current = _json(demo_db, capsys, "rating", "current", "1", "--as-of", "2026-03-02")
    assert isinstance(current, dict)
    assert current["method"] == "lrfd"

    closure = _json(
        demo_db,
        capsys,
        "closure",
        "plan",
        "1",
        "--kind",
        "lane",
        "--starts-on",
        "2026-04-01",
        "--ends-on",
        "2026-04-03",
        "--reason",
        "joint repair",
    )
    assert isinstance(closure, dict)
    activated = _json(demo_db, capsys, "closure", "activate", str(closure["id"]))
    assert isinstance(activated, dict)
    assert activated["status"] == "active"

    permit = _json(
        demo_db,
        capsys,
        "permit",
        "issue",
        "1",
        "--code",
        "P-001",
        "--vehicle",
        "crane",
        "--valid-from",
        "2026-04-01",
        "--valid-to",
        "2026-04-02",
        "--gross-t",
        "38",
        "--axle-t",
        "12",
    )
    assert isinstance(permit, dict)
    used = _json(demo_db, capsys, "permit", "use", str(permit["id"]))
    assert isinstance(used, dict)
    assert used["status"] == "used"
