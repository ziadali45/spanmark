"""Operational health check for the database and configuration."""

from __future__ import annotations

import os
from typing import Any

from spanmark import __version__
from spanmark.errors import EnvironmentError_
from spanmark.schema import MIGRATIONS
from spanmark.store import Store
from spanmark.validation import require_finite_range, require_int_range, state_result


def health_check(store: Store) -> dict[str, Any]:
    integrity = store.fetch_one("PRAGMA integrity_check")
    applied = store.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
    applied_versions = [int(row["version"]) for row in applied]
    expected = [version for version, _ in MIGRATIONS]
    bridges = store.fetch_one("SELECT COUNT(*) AS n FROM bridges")
    integrity_value = str(integrity["integrity_check"]) if integrity else "unknown"
    status = "ok" if integrity_value == "ok" and applied_versions == expected else "degraded"
    return state_result(
        status,
        status=status,
        version=__version__,
        database=str(store.path),
        integrity=integrity_value,
        migrations_applied=applied_versions,
        migrations_expected=expected,
        bridges=int(bridges["n"]) if bridges else 0,
        sentry_configured=bool(os.environ.get("SENTRY_DSN", "").strip()),
    )


def require_healthy(store: Store) -> dict[str, Any]:
    """Health check that fails loudly when degraded.

    Container healthchecks and monitoring probes key off the exit
    code, so a degraded database must not report success: the CLI
    health command raises instead of printing a degraded dict with
    exit 0.
    """
    result = health_check(store)
    if result["status"] != "ok":
        raise EnvironmentError_(
            "health check degraded: "
            f"integrity={result['integrity']} "
            f"migrations_applied={result['migrations_applied']} "
            f"migrations_expected={result['migrations_expected']}"
        )
    return result


def database_growth(
    *,
    database_mb: float,
    growth_mb_per_year: float,
    disk_free_mb: float,
    audit_share_of_database: float,
    bridges: int,
) -> dict[str, Any]:
    """When the register outgrows its disk, and what fills it.

    A bridge register grows by readings and audit rows,
    not by bridges, so size per bridge says little and
    growth per year says everything. The audit trail is
    usually the largest table and the one nobody may
    prune casually, because it is the evidence; naming
    its share separates a database that is large because
    the network is large from one that is large because
    every mutation is remembered forever. Years of disk
    left at current growth is the planning figure: below
    two years, storage stops being an operational detail
    and becomes a procurement with a deadline the data
    chose.
    """
    size = require_finite_range(database_mb, "database_mb", 0.0, 10_000_000.0)
    growth = require_finite_range(growth_mb_per_year, "growth_mb_per_year", 0.0, 10_000_000.0)
    free = require_finite_range(disk_free_mb, "disk_free_mb", 0.0, 100_000_000.0)
    audit_share = require_finite_range(audit_share_of_database, "audit_share_of_database", 0.0, 1.0)
    count = require_int_range(bridges, "bridges", 0, 10_000_000)
    years_left = free / growth if growth else None
    if years_left is not None and years_left < 2.0:
        verdict = "disk_exhausted_within_two_years"
    elif audit_share >= 0.6:
        verdict = "audit_trail_dominates_database"
    elif years_left is not None and years_left < 5.0:
        verdict = "storage_planning_due"
    else:
        verdict = "database_growth_comfortable"
    return state_result(
        verdict,
        database_mb=size,
        years_of_disk_left=round(years_left, 2) if years_left is not None else None,
        mb_per_bridge=round(size / count, 3) if count else None,
        audit_share=audit_share,
    )


def migration_posture(
    *,
    migrations_applied: int,
    migrations_expected: int,
    days_since_last_migration: float,
    backup_before_migration_share: float,
    downgrade_tested_share: float,
) -> dict[str, Any]:
    """Whether schema change is controlled or improvised.

    A register whose applied migrations lag the code is
    running against a schema its queries do not expect,
    and the failures arrive as missing columns in
    production rather than errors in testing. Backup
    before migration states whether a bad migration is
    recoverable or a data-loss event; downgrade testing
    states whether rollback is a plan or a hope. Long
    quiet periods cut both ways: stability, or a schema
    nobody dares touch because the last change hurt.
    """
    applied = require_finite_range(float(migrations_applied), "migrations_applied", 0.0, 100_000.0)
    expected = require_finite_range(
        float(migrations_expected), "migrations_expected", 0.0, 100_000.0
    )
    quiet = require_finite_range(
        days_since_last_migration, "days_since_last_migration", 0.0, 100_000.0
    )
    backup = require_finite_range(
        backup_before_migration_share, "backup_before_migration_share", 0.0, 1.0
    )
    downgrade = require_finite_range(downgrade_tested_share, "downgrade_tested_share", 0.0, 1.0)
    lag = int(expected - applied)
    if lag > 0:
        verdict = "schema_behind_code_migrations_pending"
    elif backup < 0.9:
        verdict = "migrations_run_without_backup"
    elif downgrade < 0.5:
        verdict = "rollback_untested_hope_not_plan"
    elif quiet >= 730.0:
        verdict = "schema_untouched_two_years"
    else:
        verdict = "migration_posture_controlled"
    return state_result(
        verdict,
        migrations_applied=int(applied),
        migrations_pending=lag,
        backup_before_migration_share=backup,
        downgrade_tested_share=downgrade,
    )
