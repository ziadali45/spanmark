from __future__ import annotations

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
