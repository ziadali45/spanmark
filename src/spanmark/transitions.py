"""Shared state-transition guard.

Every lifecycle module declares its transition table; this helper is
the one place that checks a move against the table and raises the
typed error, so wording and exit codes stay identical everywhere.
"""

from __future__ import annotations

from spanmark.errors import StateError


def require_transition(
    table: dict[str, tuple[str, ...]], *, label: str, current: str, target: str
) -> None:
    if current not in table:
        raise StateError(f"{label} has unknown status {current}")
    if target not in table[current]:
        raise StateError(f"{label} cannot move from {current} to {target}")
