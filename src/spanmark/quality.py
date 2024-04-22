"""Data-quality checks over the register.

Each check is one set-based query returning the offending records.
Checks find gaps the write path cannot prevent: a bridge with no
spans yet, a rating about to lapse, an element never inspected.
A clean run returns an empty list per check, which is an answer,
not an absence of one.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import parse_date


def bridges_without_spans(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.name FROM bridges b
        WHERE b.status != 'retired'
          AND NOT EXISTS (SELECT 1 FROM spans s WHERE s.bridge_id = b.id)
        ORDER BY b.code
        """
    )


def spans_without_elements(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT s.id, s.number, b.code AS bridge_code FROM spans s
        JOIN bridges b ON b.id = s.bridge_id
        WHERE NOT EXISTS (SELECT 1 FROM elements e WHERE e.span_id = s.id)
        ORDER BY b.code, s.number
        """
    )


def bridges_without_current_rating(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT b.id, b.code, b.name FROM bridges b
        WHERE b.status IN ('open', 'restricted')
          AND NOT EXISTS (
              SELECT 1 FROM load_ratings r
              WHERE r.bridge_id = b.id
                AND r.effective_on <= ? AND r.expires_on >= ?
          )
        ORDER BY b.code
        """,
        (day, day),
    )


def elements_never_inspected(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT e.id, e.kind, s.number AS span_number, b.code AS bridge_code
        FROM elements e
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE b.status != 'retired'
          AND NOT EXISTS (SELECT 1 FROM findings f WHERE f.element_id = e.id)
        ORDER BY b.code, s.number, e.kind
        """
    )


def stale_open_defects(store: Store, *, as_of: str, days: int = 365) -> list[dict[str, Any]]:
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT d.id, d.category, d.severity, d.discovered_on,
               CAST(julianday(?) - julianday(d.discovered_on) AS INTEGER) AS age_days,
               b.code AS bridge_code
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE d.status = 'open'
          AND julianday(?) - julianday(d.discovered_on) > ?
        ORDER BY age_days DESC, d.id
        """,
        (day, day, days),
    )


def quality_report(store: Store, *, as_of: str) -> dict[str, Any]:
    checks = {
        "bridges_without_spans": bridges_without_spans(store),
        "spans_without_elements": spans_without_elements(store),
        "bridges_without_current_rating": bridges_without_current_rating(store, as_of=as_of),
        "elements_never_inspected": elements_never_inspected(store),
        "stale_open_defects": stale_open_defects(store, as_of=as_of),
    }
    return {
        "as_of": as_of,
        "issue_count": sum(len(rows) for rows in checks.values()),
        "checks": {name: len(rows) for name, rows in checks.items()},
        "details": checks,
    }
