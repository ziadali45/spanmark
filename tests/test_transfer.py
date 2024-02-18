from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from spanmark import transfer
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _payload(code: str) -> dict[str, Any]:
    return {
        "bridges": [
            {
                "code": code,
                "name": "New",
                "route": "R1",
                "crossing": "Creek",
                "year_built": 2001,
                "length_m": 40.0,
                "width_m": 8.0,
                "lanes": 1,
                "owner": "Town",
            }
        ]
    }


def test_export_and_import_round_trip(store: Store) -> None:
    make_bridge(store)
    document = transfer.export_json(store)
    assert document["bridges"][0]["code"] == "BR-001"
    fresh = Store(":memory:")
    try:
        assert transfer.import_bridges(fresh, actor=ACTOR, document=_payload("BR-100")) == 1
        assert transfer.export_json(fresh)["bridges"][0]["code"] == "BR-100"
    finally:
        fresh.close()


def test_import_rejects_unknown_fields_and_bad_rows(store: Store) -> None:
    with pytest.raises(ValidationError, match="invalid"):
        transfer.import_bridges(store, actor=ACTOR, document={"bridges": [], "surprise": 1})
    with pytest.raises(ValidationError, match=r"bridges\[0\]"):
        transfer.import_bridges(store, actor=ACTOR, document=_payload("bad code"))
    assert transfer.export_json(store)["bridges"] == []


def test_backup_creates_private_copy(tmp_path: Path) -> None:
    database = Store(tmp_path / "live.db")
    try:
        make_bridge(database)
        target = transfer.backup_database(database, tmp_path / "copy.db")
    finally:
        database.close()
    assert target.exists()
    assert oct(target.stat().st_mode)[-3:] == "600"
    replica = Store(target)
    try:
        assert transfer.export_json(replica)["bridges"][0]["code"] == "BR-001"
    finally:
        replica.close()


def test_backup_refuses_existing_destination(tmp_path: Path) -> None:
    database = Store(tmp_path / "live.db")
    try:
        target = transfer.backup_database(database, tmp_path / "copy.db")
        with pytest.raises(ValidationError, match="already exists"):
            transfer.backup_database(database, target)
    finally:
        database.close()


def test_load_json_file_errors(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{nope", encoding="utf-8")
    with pytest.raises(ValidationError, match="not valid JSON"):
        transfer.load_json_file(broken)
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"bridges": []}), encoding="utf-8")
    assert transfer.load_json_file(good) == {"bridges": []}
