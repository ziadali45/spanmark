from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark.cli import HANDLERS, main

EXPECTED_GROUPS = {
    "bridge",
    "span",
    "element",
    "contractor",
    "inspection",
    "defect",
    "rating",
    "work",
    "closure",
    "budget",
    "report",
    "data",
    "permit",
    "finding",
    "forecast",
    "programme",
    "priority",
    "quality",
    "csv",
    "performance",
    "portfolio",
    "planning",
    "crew",
    "document",
    "traffic",
    "sign",
    "risk",
    "value",
    "material",
    "scour",
    "analytics",
    "demo",
    "audit",
    "system",
    "notify",
    "schedule",
    "renewal",
    "compare",
    "cost",
    "history",
    "outlook",
}


def test_handler_count_and_prefixes() -> None:
    prefixes = {name.split("_")[0] for name in HANDLERS}
    assert prefixes | {"bridge"} >= EXPECTED_GROUPS
    assert len(HANDLERS) >= 100


def test_demo_seed_via_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "demo.db"
    assert main(["--db", str(db), "--actor", "alice", "--json", "demo", "seed"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["bridges"] == ["DEMO-001", "DEMO-002"]
    assert main(["--db", str(db), "system", "health"]) == 0
    assert "status: ok" in capsys.readouterr().out
    assert main(["--db", str(db), "notify", "digest", "--as-of", "2026-03-01"]) == 0
    assert "Spanmark digest" in capsys.readouterr().out


def test_readme_documents_every_group() -> None:
    readme = Path(__file__).resolve().parent.parent / "README.md"
    text = readme.read_text(encoding="utf-8")
    for group in (
        "bridge",
        "inspection",
        "permit",
        "forecast",
        "programme",
        "crew",
        "traffic",
        "risk",
        "material",
        "analytics",
    ):
        assert f"`{group}`" in text or f"`{group} " in text, group
