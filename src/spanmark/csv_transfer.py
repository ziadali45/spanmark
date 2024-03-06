"""CSV export of registers and CSV bridge import.

CSV is how bridge lists arrive from other authorities, so import is
strict: exact header, every row parsed with the same validation as
the CLI, first bad row aborts with its line number and nothing is
imported. Export writes stable column order for diffing.
"""

from __future__ import annotations

import csv
import io
from typing import Any

from spanmark import bridges
from spanmark.errors import ValidationError
from spanmark.store import Store

BRIDGE_COLUMNS = (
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


def bridges_to_csv(store: Store) -> str:
    rows = bridges.list_bridges(store)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(BRIDGE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row[column] for column in BRIDGE_COLUMNS})
    return buffer.getvalue()


def defects_to_csv(store: Store) -> str:
    rows = store.fetch_all(
        """
        SELECT d.id, b.code AS bridge_code, e.kind AS element_kind,
               d.category, d.severity, d.status, d.discovered_on,
               d.estimated_cost_cents
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        ORDER BY d.severity, d.id
        """
    )
    columns = [
        "id",
        "bridge_code",
        "element_kind",
        "category",
        "severity",
        "status",
        "discovered_on",
        "estimated_cost_cents",
    ]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def _parse_number(value: str, field: str, line: int) -> float:
    try:
        return float(value)
    except ValueError:
        raise ValidationError(f"line {line}: {field} must be a number") from None


def _parse_int(value: str, field: str, line: int) -> int:
    try:
        return int(value)
    except ValueError:
        raise ValidationError(f"line {line}: {field} must be an integer") from None


def import_bridges_csv(store: Store, *, actor: str, text: str) -> int:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != list(BRIDGE_COLUMNS):
        raise ValidationError("csv header must be exactly: " + ",".join(BRIDGE_COLUMNS))
    imported = 0
    with store.transaction():
        for line, row in enumerate(reader, start=2):
            if None in row.values() or row.get(None):
                raise ValidationError(f"line {line}: wrong number of fields")
            try:
                bridges.create_bridge(
                    store,
                    actor=actor,
                    code=row["code"],
                    name=row["name"],
                    route=row["route"],
                    crossing=row["crossing"],
                    year_built=_parse_int(row["year_built"], "year_built", line),
                    length_m=_parse_number(row["length_m"], "length_m", line),
                    width_m=_parse_number(row["width_m"], "width_m", line),
                    lanes=_parse_int(row["lanes"], "lanes", line),
                    owner=row["owner"],
                )
            except ValidationError as exc:
                if str(exc).startswith("line "):
                    raise
                raise ValidationError(f"line {line}: {exc}") from None
            imported += 1
    return imported


def work_orders_to_csv(store: Store) -> str:
    rows: list[dict[str, Any]] = store.fetch_all(
        """
        SELECT w.code, b.code AS bridge_code, w.title, w.priority,
               w.status, w.estimated_cents, w.actual_cents,
               w.planned_start, w.completed_on
        FROM work_orders w JOIN bridges b ON b.id = w.bridge_id
        ORDER BY w.id
        """
    )
    columns = [
        "code",
        "bridge_code",
        "title",
        "priority",
        "status",
        "estimated_cents",
        "actual_cents",
        "planned_start",
        "completed_on",
    ]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {column: ("" if row[column] is None else row[column]) for column in columns}
        )
    return buffer.getvalue()
