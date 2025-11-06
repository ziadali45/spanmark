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
from spanmark.validation import require_finite_range, require_int_range, state_result

BRIDGE_COLUMNS = bridges.BRIDGE_FIELDS


def _to_csv(rows: list[dict[str, Any]], columns: list[str]) -> str:
    """Rows as CSV with stable column order, for diffing exports."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {column: ("" if row[column] is None else row[column]) for column in columns}
        )
    return buffer.getvalue()


def bridges_to_csv(store: Store) -> str:
    return _to_csv(bridges.list_bridges(store), list(BRIDGE_COLUMNS))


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
    columns = ["id", "bridge_code", "element_kind", "category", "severity", "status"]
    return _to_csv(rows, [*columns, "discovered_on", "estimated_cost_cents"])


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
    return _to_csv(rows, columns)


def import_readiness(
    *,
    rows_offered: int,
    rows_valid_share: float,
    duplicate_codes: int,
    columns_recognised_share: float,
    units_declared: int,
) -> dict[str, Any]:
    """Whether an incoming bridge list is safe to import.

    Bridge lists arrive from other authorities in the
    shape their system happened to export, and the
    failures are never exotic: a column renamed, lengths
    in feet under a metres header, codes duplicated
    because two districts both numbered from one. Strict
    import already refuses the file at the first bad row;
    readiness is the earlier question of whether the file
    is worth repairing at all, and which repair matters.
    Duplicate codes outrank everything, because importing
    them merges two bridges into one record and every
    later inspection lands on whichever the code resolves
    to. Undeclared units come next, since a length wrong
    by a factor of three passes every range check a
    short bridge would. A file mostly valid with columns
    recognised is an afternoon of fixes; a file half
    valid is a different authority's register wearing a
    familiar header.
    """
    offered = require_int_range(rows_offered, "rows_offered", 0, 10_000_000)
    valid = require_finite_range(rows_valid_share, "rows_valid_share", 0.0, 1.0)
    duplicates = require_int_range(duplicate_codes, "duplicate_codes", 0, 10_000_000)
    columns = require_finite_range(columns_recognised_share, "columns_recognised_share", 0.0, 1.0)
    units = require_int_range(units_declared, "units_declared", 0, 1)
    if duplicates > 0:
        verdict = "duplicate_codes_resolve_before_import"
    elif units == 0:
        verdict = "units_undeclared_confirm_before_import"
    elif columns < 0.8:
        verdict = "columns_unrecognised_map_first"
    elif valid >= 0.95:
        verdict = "import_ready_after_row_repairs"
    elif valid >= 0.7:
        verdict = "import_repairable_with_effort"
    else:
        verdict = "file_not_worth_repairing"
    return state_result(
        verdict,
        rows_offered=offered,
        rows_needing_repair=round(offered * (1.0 - valid)),
        duplicate_codes=duplicates,
    )


def export_fidelity(
    *,
    rows_exported: int,
    rows_in_register: int,
    columns_exported_share: float,
    round_trip_loss_share: float,
    encoding_errors: int,
) -> dict[str, Any]:
    """Whether an export carries the register or a shadow.

    Row coverage and column coverage state what
    left; round-trip loss states what re-import
    would silently drop; encoding errors state
    whose names the file mangles. An export that
    loses a fifth on return is a summary, not a
    transfer.
    """
    exported = require_finite_range(float(rows_exported), "rows_exported", 0.0, 100_000_000.0)
    register = require_finite_range(float(rows_in_register), "rows_in_register", 1.0, 100_000_000.0)
    columns = require_finite_range(columns_exported_share, "columns_exported_share", 0.0, 1.0)
    loss = require_finite_range(round_trip_loss_share, "round_trip_loss_share", 0.0, 1.0)
    errors = require_finite_range(float(encoding_errors), "encoding_errors", 0.0, 10_000_000.0)
    coverage = exported / register
    if loss >= 0.2:
        verdict = "round_trip_loses_a_fifth_summary_not_transfer"
    elif coverage < 0.9:
        verdict = "export_omits_tenth_of_register"
    elif errors > 0:
        verdict = "encoding_mangles_names"
    elif columns < 0.8:
        verdict = "columns_left_behind"
    else:
        verdict = "export_faithful"
    return state_result(
        verdict,
        row_coverage_share=round(coverage, 4),
        columns_exported_share=columns,
        round_trip_loss_share=loss,
    )
