"""The shared shape of a component-register migration.

Every component register migration creates the same core: an entry
table whose code is unique on its bridge, condition-graded and
starting in service, a readings table naming its parent, the day,
and who measured, and the two indexes those lookups need. Stating
that shape once means a register migration lists only its own
columns; the tables, columns, and indexes each migration number
creates are exactly the ones it has always created.
"""

from __future__ import annotations

import re

from spanmark.errors import ValidationError

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")

# Columns nearly every component register carries, stated once
# so a type or nullability change cannot drift between tables.
LOCATION_COLUMN = "location TEXT NOT NULL"
INSTALLED_ON_COLUMN = "installed_on TEXT NOT NULL"
DESIGN_LIFE_COLUMN = "design_life_years INTEGER NOT NULL"
RENEWAL_COST_COLUMN = "renewal_cost_cents INTEGER NOT NULL"


def _identifier(name: str) -> str:
    """One schema identifier, refused unless plainly a name.

    Table, column, and index names reach DDL text, where bound
    parameters cannot go, so each is checked against the closed
    shape every register name already follows.
    """
    if not _IDENTIFIER.match(name):
        raise ValidationError(f"invalid schema identifier: {name!r}")
    return name


def component_migration(
    number: int,
    table: str,
    readings_table: str,
    parent_key: str,
    columns: tuple[str, ...],
    reading_columns: tuple[str, ...],
    bridge_index: str | None = None,
    readings_index: str | None = None,
) -> tuple[int, str]:
    """One register migration: entry table, readings table, indexes.

    Index names derive from the tables they index, following
    the naming shipped migrations already use; the two
    registers whose historical names break that pattern
    state theirs explicitly, because a shipped migration's
    index names never change.
    """
    table = _identifier(table)
    readings_table = _identifier(readings_table)
    parent_key = _identifier(parent_key)
    bridge_index = _identifier(bridge_index or f"idx_{table}_bridge")
    readings_index = _identifier(
        readings_index or f"idx_{readings_table}_{parent_key.removesuffix('_id')}"
    )
    own = ",\n            ".join(columns)
    measured = ",\n            ".join(reading_columns)
    sql = f"""
        CREATE TABLE {table} (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            {own},
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE {readings_table} (
            id INTEGER PRIMARY KEY,
            {parent_key} INTEGER NOT NULL REFERENCES {table}(id),
            measured_on TEXT NOT NULL,
            {measured},
            measured_by TEXT NOT NULL
        );
        CREATE INDEX {_identifier(bridge_index)}
            ON {table}(bridge_id, status);
        CREATE INDEX {_identifier(readings_index)}
            ON {readings_table}({parent_key}, measured_on);
        """
    return (number, sql)
