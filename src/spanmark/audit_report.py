"""Audit trail reporting: who did what, and entity history."""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date


def actor_activity(store: Store) -> list[dict[str, Any]]:
    return store.fetch_all(
        """
        SELECT actor, COUNT(*) AS actions,
               COUNT(DISTINCT entity) AS entity_kinds,
               MIN(created_at) AS first_action_at,
               MAX(created_at) AS last_action_at
        FROM audit_log
        GROUP BY actor
        ORDER BY actions DESC, actor
        """
    )


def entity_history(store: Store, *, entity: str, entity_id: int) -> list[dict[str, Any]]:
    return store.fetch_all(
        "SELECT * FROM audit_log WHERE entity = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    )


def actions_between(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    starts = parse_date(starts_on, "starts_on")
    ends = parse_date(ends_on, "ends_on")
    if ends < starts:
        raise ValidationError("ends_on must not be before starts_on")
    return store.fetch_all(
        """
        SELECT DATE(created_at) AS day, entity, action, COUNT(*) AS actions
        FROM audit_log
        WHERE DATE(created_at) >= ? AND DATE(created_at) <= ?
        GROUP BY day, entity, action
        ORDER BY day, entity, action
        """,
        (starts.isoformat(), ends.isoformat()),
    )


def recent_actions(store: Store, *, limit: int = 50) -> list[dict[str, Any]]:
    if limit < 1 or limit > 1000:
        raise ValidationError("limit must be between 1 and 1000")
    return store.fetch_all("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
