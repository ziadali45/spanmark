from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from spanmark import bridges
from spanmark.errors import NotFoundError, ValidationError
from spanmark.schema import MIGRATIONS
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_migrations_contiguous_and_applied(store: Store) -> None:
    versions = [version for version, _ in MIGRATIONS]
    assert versions == list(range(1, len(versions) + 1))
    applied = store.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
    assert [row["version"] for row in applied] == versions


def test_latest_register_tables_exist(store: Store) -> None:
    rows = store.fetch_all(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name IN ('machinery_units', 'machinery_readings', "
        "'navmark_units', 'navmark_readings', 'openings', "
        "'tide_gauges', 'tide_readings') ORDER BY name"
    )
    assert [row["name"] for row in rows] == [
        "machinery_readings",
        "machinery_units",
        "navmark_readings",
        "navmark_units",
        "openings",
        "tide_gauges",
        "tide_readings",
    ]


def test_transaction_rolls_back_on_error(store: Store) -> None:
    with pytest.raises(ValidationError), store.transaction():
        make_bridge(store)
        raise ValidationError("abort")
    assert bridges.list_bridges(store) == []


def test_nested_transaction_joins_outer(store: Store) -> None:
    with store.transaction():
        bridge = make_bridge(store)
        with store.transaction():
            bridges.set_bridge_status(
                store, actor=ACTOR, bridge_id=bridge["id"], status="restricted"
            )
    assert bridges.get_bridge(store, bridge["id"])["status"] == "restricted"


def test_write_transaction_excludes_second_writer(tmp_path: Path) -> None:
    """BEGIN IMMEDIATE: a second writer cannot interleave.

    Check-then-write rules re-read inside the transaction;
    that only holds if no other writer commits between
    the check and the write.
    """
    path = tmp_path / "shared.db"
    first = Store(path)
    second = Store(path)
    second.conn.execute("PRAGMA busy_timeout = 50")
    try:
        with first.transaction():
            make_bridge(first)
            with pytest.raises(sqlite3.OperationalError), second.transaction():
                make_bridge(second, code="BR-002")
        # Once the first writer commits, the second proceeds
        # and sees the committed row.
        with second.transaction():
            make_bridge(second, code="BR-002")
        assert [row["code"] for row in bridges.list_bridges(second)] == ["BR-001", "BR-002"]
    finally:
        first.close()
        second.close()


def test_store_waits_for_a_busy_writer(store: Store) -> None:
    row = store.conn.execute("PRAGMA busy_timeout").fetchone()
    assert row is not None
    assert row[0] == 5000


def test_blank_actor_rolls_back_mutation(store: Store) -> None:
    with pytest.raises(ValidationError):
        bridges.create_bridge(
            store,
            actor="   ",
            code="BR-900",
            name="Nowhere",
            route="R1",
            crossing="Dry Creek",
            year_built=2000,
            length_m=20.0,
            width_m=8.0,
            lanes=1,
            owner="County",
        )
    assert bridges.list_bridges(store) == []


def test_require_row_missing_raises_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError):
        store.require_row("bridges", 999)


def test_update_and_status_on_missing_row_write_no_audit(store: Store) -> None:
    with pytest.raises(NotFoundError, match="bridge 999 not found"):
        store.update_row("bridges", 999, {"name": "Ghost"}, ACTOR, "bridge", "rename", "update")
    with pytest.raises(NotFoundError, match="bridge 999 not found"):
        store.set_status("bridges", 999, "retired", ACTOR, "bridge", "open")
    assert store.fetch_all("SELECT * FROM audit_log") == []


def test_audit_written_with_mutation(store: Store) -> None:
    bridge = make_bridge(store)
    rows = store.fetch_all("SELECT actor, action, entity, entity_id FROM audit_log ORDER BY id")
    assert rows == [
        {
            "actor": ACTOR,
            "action": "create",
            "entity": "bridge",
            "entity_id": bridge["id"],
        }
    ]


def test_rows_where_fragment_is_allowlisted(store: Store) -> None:
    from spanmark.errors import ValidationError

    make_bridge(store)
    assert store.rows("bridges", "id", "id = ?", (1,))
    with pytest.raises(ValidationError, match="plain comparison"):
        store.rows("bridges", "id", "id = 1 OR 1 = 1; DROP TABLE bridges")
    with pytest.raises(ValidationError, match="plain comparison"):
        store.rows("bridges", "id", "id IN (SELECT id FROM bridges)")


def test_store_identifier_refusals(store: Store) -> None:
    with pytest.raises(ValidationError, match="unknown table"):
        store.rows("secrets", "id")
    with pytest.raises(ValidationError, match="unknown savepoint"), store.savepoint("bad name!"):
        pass
    with pytest.raises(ValidationError, match="unknown column"):
        store.insert("bridges", {"code; DROP": "x"})
    with pytest.raises(ValidationError, match="not a plain column list"):
        store.rows("bridges", "id; DROP TABLE bridges")
    with pytest.raises(ValidationError, match="unknown column"):
        store.rows_with_latest("bridges", "spans", "bridge id", "length_m")
    with pytest.raises(ValidationError, match="unknown column"):
        store.update_row(
            "bridges",
            1,
            {"name; DROP": "x"},
            actor=ACTOR,
            entity="bridge",
            detail="rename",
            action="update",
        )


def test_store_open_failure(tmp_path: Path) -> None:
    from spanmark.errors import EnvironmentError_

    with pytest.raises(EnvironmentError_, match="cannot open database"):
        Store("/proc/spanmark-nope.db")


def test_store_migration_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    from spanmark import store as store_module
    from spanmark.errors import EnvironmentError_

    monkeypatch.setattr(store_module, "MIGRATIONS", [(2, "CREATE TABLE x (id INTEGER)")])
    with pytest.raises(EnvironmentError_, match="migrations are not contiguous"):
        Store(":memory:")
    monkeypatch.setattr(store_module, "MIGRATIONS", [(1, "CREATE TABLE broken (")])
    with pytest.raises(EnvironmentError_, match="migration 1 failed"):
        Store(":memory:")
