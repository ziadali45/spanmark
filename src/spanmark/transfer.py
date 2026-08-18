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

from spanmark import bridges, structure
from spanmark.errors import EnvironmentError_, SpanError, ValidationError
from spanmark.store import TABLES, Store
from spanmark.validation import (
    require_finite_range,
    require_int_range,
    verdict_result,
)

# Export covers every register table, derived from the store
# allowlist so a new table can never silently drop out of the
# export (or out of backup verification) when it is added.
EXPORT_TABLES = tuple(sorted(TABLES))

BRIDGE_IMPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["bridges"],
    "additionalProperties": False,
    "properties": {
        "bridges": {
            "type": "array",
            "items": {
                "type": "object",
                "required": list(bridges.BRIDGE_FIELDS),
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
    unknown = [table for table in EXPORT_TABLES if table not in TABLES]
    if unknown:
        raise ValidationError(f"unknown table: {unknown[0]}")
    return {table: store.rows(table, "id") for table in EXPORT_TABLES}


def import_bridges(store: Store, *, actor: str, document: dict[str, Any]) -> int:
    try:
        jsonschema.validate(document, BRIDGE_IMPORT_SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ValidationError(f"import document invalid: {exc.message}") from None
    rows = document["bridges"]
    imported = 0
    with store.transaction():
        for index, row in enumerate(rows):
            try:
                with store.savepoint("import_row"):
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
            except SpanError as exc:
                # Only domain refusals are re-labelled with the row
                # position; a programming error propagates as itself
                # instead of disguising itself as bad user input.
                raise type(exc)(f"bridges[{index}]: {exc}") from None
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
        store.backup_to(target)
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


def _object_schema(properties: dict[str, str]) -> dict[str, Any]:
    return {
        "type": "object",
        "required": list(properties),
        "additionalProperties": False,
        "properties": {name: {"type": kind} for name, kind in properties.items()},
    }


_ELEMENT_SCHEMA = _object_schema(
    {
        "kind": "string",
        "quantity": "number",
        "unit": "string",
        "cs1": "number",
        "cs2": "number",
        "cs3": "number",
        "cs4": "number",
    }
)
_SPAN_SCHEMA = _object_schema(
    {
        "number": "integer",
        "length_m": "number",
        "structure_type": "string",
        "material": "string",
        "clearance_m": "number",
    }
)
_SPAN_SCHEMA["required"].append("elements")
_SPAN_SCHEMA["properties"]["elements"] = {"type": "array", "items": _ELEMENT_SCHEMA}
STRUCTURE_IMPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["bridge_code", "spans"],
    "additionalProperties": False,
    "properties": {
        "bridge_code": {"type": "string"},
        "spans": {"type": "array", "items": _SPAN_SCHEMA},
    },
}


def import_structure(store: Store, *, actor: str, document: dict[str, Any]) -> dict[str, int]:
    """Import spans and elements for one bridge, all or nothing."""
    try:
        jsonschema.validate(document, STRUCTURE_IMPORT_SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ValidationError(f"import document invalid: {exc.message}") from None
    spans_created = 0
    elements_created = 0
    with store.transaction():
        bridge = bridges.get_bridge_by_code(store, document["bridge_code"])
        for span_index, span_row in enumerate(document["spans"]):
            try:
                span = structure.add_span(
                    store,
                    actor=actor,
                    bridge_id=int(bridge["id"]),
                    number=span_row["number"],
                    length_m=span_row["length_m"],
                    structure_type=span_row["structure_type"],
                    material=span_row["material"],
                    clearance_m=span_row["clearance_m"],
                )
                spans_created += 1
                for element_row in span_row["elements"]:
                    structure.add_element(
                        store,
                        actor=actor,
                        span_id=int(span["id"]),
                        kind=element_row["kind"],
                        quantity=element_row["quantity"],
                        unit=element_row["unit"],
                        cs1=element_row["cs1"],
                        cs2=element_row["cs2"],
                        cs3=element_row["cs3"],
                        cs4=element_row["cs4"],
                    )
                    elements_created += 1
            except SpanError as exc:
                raise type(exc)(f"spans[{span_index}]: {exc}") from None
    return verdict_result(
        ok_state="structure_imported", spans=spans_created, elements=elements_created
    )


def verify_backup(path: str | Path) -> dict[str, Any]:
    """Open a backup read-only in spirit and report its contents.

    Integrity is checked with SQLite's own pragma; table counts prove
    the file is a Spanmark database rather than any SQLite file.
    """
    target = Path(path)
    if not target.exists():
        raise EnvironmentError_(f"backup not found: {target}")
    try:
        conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise EnvironmentError_(f"cannot open backup {target}: {exc}") from exc
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        missing = [table for table in EXPORT_TABLES if table not in tables]
        counts = {}
        for table in EXPORT_TABLES:
            # Identifiers cannot be bound parameters, so only
            # allowlisted table names ever reach the SQL text.
            if table in tables and table in TABLES:
                counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    except sqlite3.Error as exc:
        raise EnvironmentError_(f"backup verification failed: {exc}") from exc
    finally:
        conn.close()
    verified = bool(integrity and integrity[0] == "ok" and not missing)
    return verdict_result(
        (verified, "backup_verified"),
        ok_state="backup_unusable",
        path=str(target),
        integrity=integrity[0] if integrity else "unknown",
        missing_tables=missing,
        counts=counts,
        ok=verified,
    )


def backup_posture(
    *,
    hours_since_backup: float,
    backups_retained: int,
    restore_tested_days_ago: float,
    offsite_copies: int,
    mutations_per_day: float,
) -> dict[str, Any]:
    """Whether the register could survive losing its disk.

    The bridge register is the memory of every inspection,
    defect, and rating the network owns; losing it is not
    an IT inconvenience but the loss of the evidence base
    for every posting and programme. Posture therefore
    measures exposure in the units that hurt: mutations
    since the last backup are the work that would have to
    be reconstructed from paper, retained backups are the
    depth of history if corruption is discovered late,
    and offsite copies are the difference between a disk
    failure and a building fire. The restore test is the
    term most often missing, because a backup that has
    never been restored is a hypothesis — the first
    restore should not be the one performed under
    incident conditions, discovering the missing table
    or the truncated file with the network waiting.
    """
    hours = require_finite_range(hours_since_backup, "hours_since_backup", 0.0, 100_000.0)
    retained = require_int_range(backups_retained, "backups_retained", 0, 100_000)
    tested = require_finite_range(
        restore_tested_days_ago, "restore_tested_days_ago", 0.0, 100_000.0
    )
    offsite = require_int_range(offsite_copies, "offsite_copies", 0, 1_000)
    mutations = require_finite_range(mutations_per_day, "mutations_per_day", 0.0, 1_000_000.0)
    exposed = mutations * hours / 24.0
    return verdict_result(
        (retained == 0, "no_backups_retained"),
        (offsite == 0, "backups_share_the_building_risk"),
        (tested > 90.0, "restore_never_recently_tested"),
        (exposed > 500.0, "backup_interval_exposes_too_much_work"),
        ok_state="backup_posture_sound",
        mutations_exposed=round(exposed, 2),
        backups_retained=retained,
        offsite_copies=offsite,
    )


def migration_rehearsal(
    *,
    rehearsals_run: int,
    production_rows: int,
    rehearsal_rows: int,
    rehearsal_duration_hours: float,
    cutover_window_hours: float,
) -> dict[str, Any]:
    """Whether a data migration has been rehearsed at scale.

    A rehearsal on a tenth of the rows proves the
    script, not the cutover. Row coverage states
    scale honesty; duration against window states
    whether the real migration fits the night it
    is promised.
    """
    rehearsals = require_finite_range(float(rehearsals_run), "rehearsals_run", 0.0, 100_000.0)
    production = require_finite_range(
        float(production_rows), "production_rows", 1.0, 1_000_000_000.0
    )
    rehearsal = require_finite_range(float(rehearsal_rows), "rehearsal_rows", 0.0, 1_000_000_000.0)
    duration = require_finite_range(
        rehearsal_duration_hours, "rehearsal_duration_hours", 0.0, 100_000.0
    )
    window = require_finite_range(cutover_window_hours, "cutover_window_hours", 0.0, 100_000.0)
    coverage = rehearsal / production
    projected = duration / coverage if coverage else 0.0
    return verdict_result(
        (rehearsals == 0, "migration_never_rehearsed"),
        (coverage < 0.5, "rehearsal_at_fraction_of_scale"),
        (projected > window, "projected_cutover_exceeds_window"),
        (rehearsals >= 2 and coverage >= 0.9, "migration_rehearsed_at_scale"),
        ok_state="migration_partially_rehearsed",
        rehearsal_coverage_share=round(coverage, 4),
        projected_duration_hours=round(projected, 2),
        cutover_window_hours=window,
    )
