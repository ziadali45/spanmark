"""Bridge document register: drawings, reports, certificates.

Documents are references, not file storage: title, kind, external
reference, issue and optional expiry. Expiring certificates surface
in the same way expiring ratings do.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date, require_actor, require_choice, require_text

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
    actor = require_actor(actor)
    issued = parse_date(issued_on, "issued_on")
    expires = parse_date(expires_on, "expires_on") if expires_on else None
    if expires is not None and expires <= issued:
        raise ValidationError("expires_on must be after issued_on")
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": require_choice(kind, "kind", DOCUMENT_KINDS),
        "title": require_text(title, "title"),
        "reference": require_text(reference, "reference", max_length=300),
        "issued_on": issued.isoformat(),
        "expires_on": expires.isoformat() if expires else None,
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        duplicate = store.fetch_one(
            "SELECT id FROM documents WHERE bridge_id = ? AND reference = ?",
            (bridge_id, values["reference"]),
        )
        if duplicate is not None:
            raise ValidationError("this reference is already registered for the bridge")
        document_id = store.insert("documents", values)
        store.audit(actor, "register", "document", document_id, str(values["kind"]))
        return store.require_row("documents", document_id, "document")


def list_documents(
    store: Store, *, bridge_id: int | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    if kind is not None:
        require_choice(kind, "kind", DOCUMENT_KINDS)
    return store.fetch_all(
        """
        SELECT d.*, b.code AS bridge_code FROM documents d
        JOIN bridges b ON b.id = d.bridge_id
        WHERE (? IS NULL OR d.bridge_id = ?) AND (? IS NULL OR d.kind = ?)
        ORDER BY d.issued_on DESC, d.id DESC
        """,
        (bridge_id, bridge_id, kind, kind),
    )


def expiring_documents(store: Store, *, as_of: str, within_days: int = 90) -> list[dict[str, Any]]:
    if within_days < 0:
        raise ValidationError("within_days must not be negative")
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
        (day, day, day, within_days),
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
