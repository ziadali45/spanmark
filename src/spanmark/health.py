"""Operational health check for the database and configuration."""

from __future__ import annotations

import os
from typing import Any

from spanmark import __version__
from spanmark.schema import MIGRATIONS
from spanmark.store import Store


def health_check(store: Store) -> dict[str, Any]:
    integrity = store.fetch_one("PRAGMA integrity_check")
    applied = store.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
    applied_versions = [int(row["version"]) for row in applied]
    expected = [version for version, _ in MIGRATIONS]
    bridges = store.fetch_one("SELECT COUNT(*) AS n FROM bridges")
    integrity_value = str(integrity["integrity_check"]) if integrity else "unknown"
    return {
        "status": "ok"
        if integrity_value == "ok" and applied_versions == expected
        else "degraded",
        "version": __version__,
        "database": str(store.path),
        "integrity": integrity_value,
        "migrations_applied": applied_versions,
        "migrations_expected": expected,
        "bridges": int(bridges["n"]) if bridges else 0,
        "sentry_configured": bool(os.environ.get("SENTRY_DSN", "").strip()),
    }
