"""Bridge document register: drawings, reports, certificates.

Documents are references, not file storage: title, kind, external
reference, issue and optional expiry. Expiring certificates surface
in the same way expiring ratings do.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_choice,
    parse_date,
    require_choice,
    require_count,
    require_text,
    require_window,
    rows_with_state,
)

DOCUMENT_KINDS = (
    "drawing",
    "inspection_report",
    "load_rating_report",
    "certificate",
    "manual",
    "photo_set",
    "correspondence",
)


def register_document(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    title: str,
    reference: str,
    issued_on: str,
    expires_on: str | None = None,
) -> dict[str, Any]:
    if expires_on:
        issued, expires = require_window(
            issued_on,
            expires_on,
            start_field="issued_on",
            end_field="expires_on",
            strict=True,
        )
    else:
        issued, expires = parse_date(issued_on, "issued_on"), None
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": require_choice(kind, "kind", DOCUMENT_KINDS),
        "title": require_text(title, "title"),
        "reference": require_text(reference, "reference", max_length=300),
        "issued_on": issued.isoformat(),
        "expires_on": expires.isoformat() if expires else None,
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        duplicate = store.fetch_one(
            "SELECT id FROM documents WHERE bridge_id = ? AND reference = ?",
            (bridge_id, values["reference"]),
        )
        if duplicate is not None:
            raise ValidationError("this reference is already registered for the bridge")
        detail = str(values["kind"])
        return store.create_row("documents", values, actor, "document", detail, "register")


def list_documents(
    store: Store, *, bridge_id: int | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    optional_choice(kind, "kind", DOCUMENT_KINDS)
    return rows_with_state(
        store.fetch_all(
            """
            SELECT d.*, b.code AS bridge_code FROM documents d
            JOIN bridges b ON b.id = d.bridge_id
            WHERE (? IS NULL OR d.bridge_id = ?) AND (? IS NULL OR d.kind = ?)
            ORDER BY d.issued_on DESC, d.id DESC
            """,
            (bridge_id, bridge_id, kind, kind),
        ),
        lambda row: f"document_{row['kind']}",
    )


def expiring_documents(store: Store, *, as_of: str, within_days: int = 90) -> list[dict[str, Any]]:
    window = require_count(within_days, "within_days", max_count=36_500, min_count=0)
    day = parse_date(as_of, "as_of").isoformat()
    return store.fetch_all(
        """
        SELECT d.*, b.code AS bridge_code,
               CAST(julianday(d.expires_on) - julianday(?) AS INTEGER) AS days_left
        FROM documents d JOIN bridges b ON b.id = d.bridge_id
        WHERE d.expires_on IS NOT NULL
          AND d.expires_on >= ? AND d.expires_on <= date(?, '+' || ? || ' days')
        ORDER BY d.expires_on, d.id
        """,
        (day, day, day, window),
    )


def document_coverage(store: Store) -> list[dict[str, Any]]:
    """Bridges missing each document kind, counted per kind in SQL."""
    return store.fetch_all(
        """
        SELECT k.kind,
               (SELECT COUNT(*) FROM bridges b
                WHERE b.status != 'retired'
                  AND NOT EXISTS (
                      SELECT 1 FROM documents d
                      WHERE d.bridge_id = b.id AND d.kind = k.kind
                  )) AS bridges_missing
        FROM (
            SELECT 'drawing' AS kind UNION ALL SELECT 'inspection_report'
            UNION ALL SELECT 'load_rating_report' UNION ALL SELECT 'certificate'
        ) k
        ORDER BY bridges_missing DESC, k.kind
        """
    )
