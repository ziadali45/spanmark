from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from spanmark import structure, transfer
from spanmark.errors import EnvironmentError_, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _document() -> dict[str, Any]:
    return {
        "bridge_code": "BR-001",
        "spans": [
            {
                "number": 1,
                "length_m": 60.0,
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
                    },
                    {
                        "kind": "girder",
                        "quantity": 10.0,
                        "unit": "each",
                        "cs1": 9.0,
                        "cs2": 1.0,
                        "cs3": 0.0,
                        "cs4": 0.0,
                    },
                ],
            }
        ],
    }


def test_import_structure_creates_spans_and_elements(store: Store) -> None:
    bridge = make_bridge(store)
    result = transfer.import_structure(store, actor=ACTOR, document=_document())
    assert result == {"state": "structure_imported", "spans": 1, "elements": 2}
    elements = structure.list_elements(store, bridge["id"])
    assert [row["kind"] for row in elements] == ["deck", "girder"]


def test_import_structure_is_atomic(store: Store) -> None:
    bridge = make_bridge(store)
    document = _document()
    document["spans"][0]["elements"][1]["cs1"] = 99.0
    with pytest.raises(ValidationError, match=r"spans\[0\]"):
        transfer.import_structure(store, actor=ACTOR, document=document)
    assert structure.list_spans(store, bridge["id"]) == []


def test_import_structure_rejects_unknown_fields(store: Store) -> None:
    make_bridge(store)
    document = _document()
    document["surprise"] = True
    with pytest.raises(ValidationError, match="invalid"):
        transfer.import_structure(store, actor=ACTOR, document=document)


def test_verify_backup_reports_counts(tmp_path: Path) -> None:
    database = Store(tmp_path / "live.db")
    try:
        make_bridge(database)
        target = transfer.backup_database(database, tmp_path / "copy.db")
    finally:
        database.close()
    result = transfer.verify_backup(target)
    assert result["ok"] is True
    assert result["integrity"] == "ok"
    assert result["counts"]["bridges"] == 1
    assert result["missing_tables"] == []
    with pytest.raises(EnvironmentError_, match="not found"):
        transfer.verify_backup(tmp_path / "missing.db")
