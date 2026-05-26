"""SQLite store: one transaction boundary per multi-row write.

Nested transaction() calls join the outer transaction, so a domain
function that composes other domain functions still commits or rolls
back as a unit. Check-then-write rules re-read inside BEGIN IMMEDIATE,
which serialises writers and closes the check/write race.
"""

from __future__ import annotations

import os
import re
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spanmark.errors import ConflictError, EnvironmentError_, NotFoundError, ValidationError
from spanmark.schema import MIGRATIONS
from spanmark.transitions import require_transition
from spanmark.validation import require_actor

# Closed allowlists: SQL identifiers only ever come from these sets,
# values are always bound parameters.
TABLES = frozenset(
    {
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
        "permits",
        "findings",
        "crews",
        "crew_bookings",
        "documents",
        "traffic_counts",
        "signs",
        "materials",
        "material_moves",
        "scour_readings",
        "expansion_joints",
        "joint_readings",
        "bearings",
        "bearing_readings",
        "coatings",
        "coating_readings",
        "drainage_assets",
        "drainage_readings",
        "barriers",
        "barrier_impacts",
        "stay_cables",
        "cable_readings",
        "fatigue_details",
        "crack_readings",
        "cathodic_systems",
        "cathodic_readings",
        "seismic_devices",
        "seismic_readings",
        "tendons",
        "tendon_readings",
        "settlement_points",
        "settlement_readings",
        "surfacing_layers",
        "surfacing_readings",
        "fenders",
        "fender_readings",
        "ground_anchors",
        "anchor_readings",
        "sensors",
        "sensor_readings",
        "lighting_units",
        "lighting_readings",
        "dehumidification_systems",
        "dehumidification_readings",
        "access_units",
        "access_readings",
        "machinery_units",
        "machinery_readings",
        "navmark_units",
        "navmark_readings",
        "openings",
        "tide_gauges",
        "tide_readings",
        "drainage_pumps",
        "pump_readings",
        "standby_generators",
        "generator_readings",
        "wim_stations",
        "wim_readings",
        "traffic_signals",
        "signal_readings",
        "barrier_machines",
        "barrier_machine_readings",
        "audit_log",
    }
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _identifier(name: str, allowed: frozenset[str], kind: str) -> str:
    if name not in allowed:
        raise ValidationError(f"unknown {kind}: {name}")
    return name


_COLUMN = re.compile(r"[a-z][a-z0-9_]*\Z")


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        try:
            if str(path) != ":memory:":
                self.path.parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(str(path), isolation_level=None)
        except (OSError, sqlite3.Error) as exc:
            raise EnvironmentError_(f"cannot open database {path}: {exc}") from exc
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        # A second writer waits for the lock instead of failing
        # on first contact; five seconds covers a slow commit
        # without hiding a genuinely stuck holder.
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self._depth = 0
        self._migrate()
        if str(path) != ":memory:":
            try:
                os.chmod(self.path, 0o600)
            except OSError as exc:
                raise EnvironmentError_(
                    f"cannot restrict database permissions {path}: {exc}"
                ) from exc

    def _migrate(self) -> None:
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        applied = {
            int(row[0]) for row in self.conn.execute("SELECT version FROM schema_migrations")
        }
        expected = [version for version, _ in MIGRATIONS]
        if expected != list(range(1, len(expected) + 1)):
            raise EnvironmentError_("migrations are not contiguous from 1")
        for version, sql in MIGRATIONS:
            if version in applied:
                continue
            try:
                # executescript commits any pending transaction first, so
                # the BEGIN must live inside the script itself.
                self.conn.executescript("BEGIN IMMEDIATE;\n" + sql)
                self.conn.execute(
                    "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (version, utc_now()),
                )
                self.conn.execute("COMMIT")
            except sqlite3.Error as exc:
                self.conn.execute("ROLLBACK")
                raise EnvironmentError_(f"migration {version} failed: {exc}") from exc

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth > 0:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        self.conn.execute("BEGIN IMMEDIATE")
        self._depth = 1
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")
        finally:
            self._depth = 0

    @contextmanager
    def savepoint(self, name: str) -> Iterator[None]:
        """One recoverable step inside a transaction.

        Callers name the step; the SQL stays here so the
        connection never leaks into domain modules. On a
        domain refusal the step rolls back and the error
        propagates for the caller to re-label.
        """
        if not _COLUMN.match(name):
            raise ValidationError(f"unknown savepoint: {name}")
        identifier = name
        self.conn.execute(f"SAVEPOINT {identifier}")
        try:
            yield
        except BaseException:
            self.conn.execute(f"ROLLBACK TO {identifier}")
            self.conn.execute(f"RELEASE {identifier}")
            raise
        else:
            self.conn.execute(f"RELEASE {identifier}")

    def backup_to(self, target: Path) -> None:
        """Copy the live database to a new file, atomically.

        SQLite's online backup reads a consistent snapshot
        even while WAL holds uncheckpointed pages; the
        connection stays behind this boundary.
        """
        replica = sqlite3.connect(str(target))
        try:
            self.conn.backup(replica)
        finally:
            replica.close()

    def close(self) -> None:
        self.conn.close()

    def insert(self, table: str, values: Mapping[str, Any]) -> int:
        _identifier(table, TABLES, "table")
        columns = list(values)
        for column in columns:
            if _COLUMN.fullmatch(column) is None:
                raise ValidationError(f"unknown column: {column}")
        placeholders = ", ".join("?" for _ in columns)
        sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
        cursor = self.conn.execute(sql, [values[column] for column in columns])
        return int(cursor.lastrowid or 0)

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        return [dict(row) for row in self.conn.execute(sql, params).fetchall()]

    def execute(self, sql: str, params: Sequence[Any] = ()) -> None:
        """Run one parameterised write through the store boundary.

        Domain modules state the SQL; the connection itself
        stays private to the store, so transaction and audit
        discipline have exactly one home.
        """
        self.conn.execute(sql, params)

    def rows(
        self,
        table: str,
        order: str,
        where: str = "",
        params: Sequence[Any] = (),
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """All rows of one register in a stated order.

        Table and order identifiers come only from code constants:
        the table is allowlisted and the order clause must be plain
        column names with optional direction, never caller text.
        Values stay bound parameters.
        """
        _identifier(table, TABLES, "table")
        if not re.fullmatch(r"[a-z_]+( (ASC|DESC))?(, [a-z_]+( (ASC|DESC))?)*", order):
            raise ValidationError(f"order {order!r} is not a plain column list")
        comparison = r"(\?|[a-z_]+) (=|!=|<|<=|>|>=) (\?|[a-z_]+|[0-9]+)"
        where_pattern = rf"\(?{comparison}( (AND|OR) \(?{comparison}\)?)*\)?"
        if where and not re.fullmatch(where_pattern, where):
            raise ValidationError(f"where {where!r} is not a plain comparison list")
        clause = f" WHERE {where}" if where else ""
        sql = f"SELECT * FROM {table}{clause} ORDER BY {order}"
        if limit is not None:
            sql += " LIMIT ?"
            params = [*params, limit]
        return self.fetch_all(sql, params)

    def rows_with_latest(
        self, table: str, readings: str, foreign_key: str, value_column: str
    ) -> list[dict[str, Any]]:
        """In-service register rows with their latest reading value.

        Component registers all ask the same question — current state
        per asset from the newest reading — so the correlated
        subquery lives once here. Identifiers come only from code
        constants: tables are allowlisted, columns must be plain
        names. The reading value arrives as ``latest_value``.
        This is the scalar form, for trend and attention scans
        that need one number per asset; registers.latest_reading_sql
        is the joined form assessments use for the full reading.
        """
        _identifier(table, TABLES, "table")
        _identifier(readings, TABLES, "table")
        for column in (foreign_key, value_column):
            if _COLUMN.fullmatch(column) is None:
                raise ValidationError(f"unknown column: {column}")
        return self.fetch_all(
            f"""
            SELECT t.*, (
                SELECT r.{value_column} FROM {readings} r
                WHERE r.{foreign_key} = t.id
                ORDER BY r.measured_on DESC, r.id DESC LIMIT 1
            ) AS latest_value
            FROM {table} t
            WHERE t.status = 'in_service'
            ORDER BY t.bridge_id, t.code
            """
        )

    def require_row(self, table: str, row_id: int) -> dict[str, Any]:
        """Fetch one row or raise NotFoundError naming the entity.

        The label is derived from the table name (``crew_bookings``
        reads as "crew booking"), so callers never repeat it.
        """
        _identifier(table, TABLES, "table")
        row = self.fetch_one(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
        if row is None:
            name = table.removesuffix("s").replace("_", " ")
            raise NotFoundError(f"{name} {row_id} not found")
        return row

    def create_row(
        self,
        table: str,
        values: Mapping[str, Any],
        actor: str,
        entity: str,
        detail: str,
        action: str = "create",
    ) -> dict[str, Any]:
        """Insert, audit, and return the row as one audited write.

        Callers validate and check references inside their own
        transaction first; this is only the repeated tail every
        register creation shares, kept here so it exists once. The
        human label is the entity name with spaces, so callers do
        not repeat it.
        """
        row_id = self.insert(table, values)
        self.audit(actor, action, entity, row_id, detail)
        return self.require_row(table, row_id)

    def create_unique(
        self,
        table: str,
        values: Mapping[str, Any],
        actor: str,
        entity: str,
        detail: str | None = None,
        conflict: str = "",
        action: str = "create",
    ) -> dict[str, Any]:
        """create_row for registers with a uniqueness rule.

        A duplicate key is a domain conflict with the caller's
        message, never a raw sqlite error leaking to the CLI. The
        audit detail defaults to the register code.
        """
        if detail is None:
            detail = str(values.get("code", ""))
        try:
            return self.create_row(table, values, actor, entity, detail, action)
        except sqlite3.IntegrityError:
            raise ConflictError(conflict) from None

    def create_on_bridge(
        self,
        table: str,
        values: Mapping[str, Any],
        actor: str,
        entity: str,
        *,
        label: str | None = None,
        detail: str | None = None,
        action: str = "create",
    ) -> dict[str, Any]:
        """Register a row that belongs to a bridge, atomically.

        Bridge-scoped registers all share this tail: the bridge must
        exist, the insert and its audit row commit together, and a
        code that is unique per bridge reports a domain conflict
        naming the register. ``label`` selects that unique-code
        behaviour; without it the row is a plain audited create with
        the caller's detail and action.
        """
        bridge_id = values["bridge_id"]
        with self.transaction():
            self.require_row("bridges", int(bridge_id))
            if label is not None:
                conflict = f"{label} code {values['code']} already exists on bridge {bridge_id}"
                return self.create_unique(table, values, actor, entity, conflict=conflict)
            return self.create_row(table, values, actor, entity, detail or "", action)

    def create_coded(
        self, table: str, values: Mapping[str, Any], actor: str, entity: str, label: str
    ) -> dict[str, Any]:
        """Register a row whose code is unique across the whole table.

        Bridges, contractors, and crews are global registers: the
        insert and its audit row commit together, and a repeated
        code is a domain conflict naming the register, never a raw
        database error.
        """
        with self.transaction():
            conflict = f"{label} code {values['code']} already exists"
            return self.create_unique(table, values, actor, entity, conflict=conflict)

    def rows_on_bridge(
        self, table: str, bridge_id: int, order: str = "code"
    ) -> list[dict[str, Any]]:
        """One bridge's register rows, refusing an unknown bridge.

        Listing a register for a bridge that does not exist is a
        not-found error, never an empty list that looks like "this
        bridge has none".
        """
        self.require_row("bridges", bridge_id)
        return self.rows(table, order, "bridge_id = ?", (bridge_id,))

    def create_reading(
        self,
        parent_table: str,
        parent_id: int,
        label: str,
        table: str,
        values: Mapping[str, Any],
        actor: str,
        entity: str,
        detail: str,
        action: str = "create",
    ) -> dict[str, Any]:
        """Record a reading against an in-service parent asset.

        Component readings share the guard: the parent must exist
        and still be in service, checked inside the same transaction
        as the insert so a status change cannot slip between the
        check and the write. The refusal names the current status.
        """
        with self.transaction():
            parent = self.require_row(parent_table, parent_id)
            if parent["status"] != "in_service":
                raise ValidationError(f"{label} is {parent['status']}, not in service")
            return self.create_row(table, values, actor, entity, detail, action)

    def set_status(
        self, table: str, row_id: int, status: str, actor: str, entity: str, current: str
    ) -> dict[str, Any]:
        """Apply a guarded status change with its audit row.

        The caller checks the transition table first; this performs
        the update, writes the ``current -> status`` audit detail,
        and returns the fresh row.
        """
        _identifier(table, TABLES, "table")
        cursor = self.conn.execute(f"UPDATE {table} SET status = ? WHERE id = ?", (status, row_id))
        if cursor.rowcount != 1:
            name = table.removesuffix("s").replace("_", " ")
            raise NotFoundError(f"{name} {row_id} not found")
        self.audit(actor, "status", entity, row_id, f"{current} -> {status}")
        return self.require_row(table, row_id)

    def transition_status(
        self,
        table: str,
        row_id: int,
        status: str,
        actor: str,
        entity: str,
        transitions: dict[str, tuple[str, ...]],
        label: str,
    ) -> dict[str, Any]:
        """Guarded status move: read current, check the table, write.

        The read, guard, update, and audit row are one transaction
        here, so no caller can check against a status that changes
        before the write. Callers with side effects between check
        and write (bridge retirement, closure activation) keep the
        manual sequence inside their own transaction, which this
        joins when nested.
        """
        with self.transaction():
            current = str(self.require_row(table, row_id)["status"])
            require_transition(transitions, label=label, current=current, target=status)
            return self.set_status(table, row_id, status, actor, entity, current)

    def update_row(
        self,
        table: str,
        row_id: int,
        values: Mapping[str, Any],
        actor: str,
        entity: str,
        detail: str,
        action: str,
    ) -> dict[str, Any]:
        """Update columns, audit, and return the row as one write.

        Column names pass the same closed check as inserts; values
        are always bound parameters. Side effects on other tables
        stay in the caller, inside the same transaction.
        """
        _identifier(table, TABLES, "table")
        columns = list(values)
        for column in columns:
            if _COLUMN.fullmatch(column) is None:
                raise ValidationError(f"unknown column: {column}")
        assignments = ", ".join(f"{column} = ?" for column in columns)
        cursor = self.conn.execute(
            f"UPDATE {table} SET {assignments} WHERE id = ?",
            [values[column] for column in columns] + [row_id],
        )
        if cursor.rowcount != 1:
            name = table.removesuffix("s").replace("_", " ")
            raise NotFoundError(f"{name} {row_id} not found")
        self.audit(actor, action, entity, row_id, detail)
        return self.require_row(table, row_id)

    def audit(self, actor: str, action: str, entity: str, entity_id: int, detail: str) -> None:
        # The audit write is the choke point every mutation passes, so
        # actor validation lives here once: a blank actor fails inside
        # the caller's transaction and the whole mutation rolls back.
        self.insert(
            "audit_log",
            {
                "actor": require_actor(actor),
                "action": action,
                "entity": entity,
                "entity_id": entity_id,
                "detail": detail,
                "created_at": utc_now(),
            },
        )
