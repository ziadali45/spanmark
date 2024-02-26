"""JSON export/import and database backup.

Import validates the document against a schema first, then inserts in
one transaction with a savepoint per row: a bad row is reported with
its position and the whole import rolls back, so a partial import is
never mistaken for a successful one.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

import jsonschema

from spanmark import bridges
from spanmark.errors import EnvironmentError_, ValidationError
from spanmark.store import TABLES, Store

EXPORT_TABLES = (
    "bridges",
    "spans",
    "elements",
    "contractors",
    "inspections",
    "defects",
    "load_ratings",
    "budgets",
    "work_orders",
    "closures",
)

BRIDGE_IMPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["bridges"],
    "additionalProperties": False,
    "properties": {
        "bridges": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "code",
                    "name",
                    "route",
                    "crossing",
                    "year_built",
                    "length_m",
                    "width_m",
                    "lanes",
                    "owner",
                ],
                "additionalProperties": False,
                "properties": {
                    "code": {"type": "string"},
                    "name": {"type": "string"},
                    "route": {"type": "string"},
                    "crossing": {"type": "string"},
                    "year_built": {"type": "integer"},
                    "length_m": {"type": "number"},
                    "width_m": {"type": "number"},
                    "lanes": {"type": "integer"},
                    "owner": {"type": "string"},
                },
            },
        }
    },
}


def export_json(store: Store) -> dict[str, Any]:
    document: dict[str, Any] = {}
    for table in EXPORT_TABLES:
        if table not in TABLES:
            raise ValidationError(f"unknown table: {table}")
        document[table] = store.fetch_all(f"SELECT * FROM {table} ORDER BY id")
    return document


def import_bridges(store: Store, *, actor: str, document: dict[str, Any]) -> int:
    try:
        jsonschema.validate(document, BRIDGE_IMPORT_SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ValidationError(f"import document invalid: {exc.message}") from None
    rows = document["bridges"]
    imported = 0
    with store.transaction():
        for index, row in enumerate(rows):
            store.conn.execute("SAVEPOINT import_row")
            try:
                bridges.create_bridge(
                    store,
                    actor=actor,
                    code=row["code"],
                    name=row["name"],
                    route=row["route"],
                    crossing=row["crossing"],
                    year_built=row["year_built"],
                    length_m=row["length_m"],
                    width_m=row["width_m"],
                    lanes=row["lanes"],
                    owner=row["owner"],
                )
            except Exception as exc:
                store.conn.execute("ROLLBACK TO import_row")
                store.conn.execute("RELEASE import_row")
                raise ValidationError(f"bridges[{index}]: {exc}") from None
            store.conn.execute("RELEASE import_row")
            imported += 1
    return imported


def backup_database(store: Store, destination: str | Path) -> Path:
    target = Path(destination)
    if str(store.path) == ":memory:":
        raise EnvironmentError_("cannot back up an in-memory database")
    if target.exists():
        raise ValidationError(f"backup destination already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        replica = sqlite3.connect(str(target))
        try:
            store.conn.backup(replica)
        finally:
            replica.close()
        os.chmod(target, 0o600)
    except (OSError, sqlite3.Error) as exc:
        raise EnvironmentError_(f"backup failed: {exc}") from exc
    return target


def load_json_file(path: str | Path) -> dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise EnvironmentError_(f"cannot read {path}: {exc}") from exc
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{path} is not valid JSON: {exc}") from None
    if not isinstance(document, dict):
        raise ValidationError("import document must be a JSON object")
    return document
