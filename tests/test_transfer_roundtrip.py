from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark import bridges, demo, transfer
from spanmark.errors import ValidationError
from spanmark.store import TABLES, Store
from tests.conftest import ACTOR

IMPORT_FIELDS = (
    "code",
    "name",
    "route",
    "crossing",
    "year_built",
    "length_m",
    "width_m",
    "lanes",
    "owner",
)


def _importable(rows: list[dict]) -> list[dict]:
    return [{field: row[field] for field in IMPORT_FIELDS} for row in rows]


def test_export_import_round_trip(store: Store, tmp_path: Path) -> None:
    demo.seed_demo(store, actor=ACTOR)
    exported = transfer.export_json(store)
    assert len(exported["bridges"]) == 2
    target = Store(tmp_path / "target.db")
    try:
        imported = transfer.import_bridges(
            target, actor=ACTOR, document={"bridges": _importable(exported["bridges"])}
        )
        assert imported == 2
        codes = [row["code"] for row in bridges.list_bridges(target)]
        assert codes == ["DEMO-001", "DEMO-002"]
    finally:
        target.close()


def test_import_rejects_bad_row_atomically(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    exported = transfer.export_json(store)
    rows = json.loads(json.dumps(_importable(exported["bridges"])))
    rows[1]["year_built"] = "not-a-year"
    target = Store(":memory:")
    with pytest.raises(ValidationError):
        transfer.import_bridges(target, actor=ACTOR, document={"bridges": rows})
    assert bridges.list_bridges(target) == []
    target.close()


def test_backup_and_verify(tmp_path: Path) -> None:
    source = Store(tmp_path / "source.db")
    try:
        demo.seed_demo(source, actor=ACTOR)
        backup = tmp_path / "backup.db"
        transfer.backup_database(source, backup)
    finally:
        source.close()
    result = transfer.verify_backup(backup)
    assert result["integrity"] == "ok"
    assert result["counts"]["bridges"] == 2


def test_export_covers_every_register_table(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    exported = transfer.export_json(store)
    assert set(exported) == set(TABLES)
    assert len(exported) == len(TABLES)
    assert exported["audit_log"]
    assert set(transfer.EXPORT_TABLES) == set(TABLES)
