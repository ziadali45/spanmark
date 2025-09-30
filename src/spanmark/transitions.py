"""Shared state-transition guard.

Every lifecycle module declares its transition table; this helper is
the one place that checks a move against the table and raises the
typed error, so wording and exit codes stay identical everywhere.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import StateError
from spanmark.validation import state_result


def require_transition(
    table: dict[str, tuple[str, ...]], *, label: str, current: str, target: str
) -> None:
    if current not in table:
        raise StateError(f"{label} has unknown status {current}")
    if target not in table[current]:
        raise StateError(f"{label} cannot move from {current} to {target}")


def transition_table_health(table: dict[str, tuple[str, ...]]) -> dict[str, Any]:
    """Structural faults in a lifecycle table, before users find them.

    A transition table is a small graph, and its faults
    are graph faults. A target that is not itself a state
    is a door into a room with no exits and no name the
    guard will recognise next time. A state nothing can
    reach is dead vocabulary that documentation will go
    on describing. A state with no outgoing moves may be
    a legitimate end — completed, cancelled, retired —
    or a trap somebody falls into by a misclick, and the
    table alone cannot say which, so terminal states are
    named for a human to confirm rather than condemned.
    Self-transitions are listed separately because some
    lifecycles allow re-recording in place and most do
    not, and the difference should be a decision rather
    than an accident of table editing. Checking the
    table itself, once, is cheaper than discovering each
    fault as a stuck record in production.
    """
    states = set(table)
    targets = {target for moves in table.values() for target in moves}
    unknown_targets = sorted(targets - states)
    unreachable = sorted(states - targets - {next(iter(table))} if table else states)
    terminal = sorted(state for state, moves in table.items() if not moves)
    self_moves = sorted(state for state, moves in table.items() if state in moves)
    if unknown_targets:
        verdict = "transition_targets_not_states"
    elif unreachable:
        verdict = "unreachable_states_in_table"
    elif self_moves:
        verdict = "self_transitions_present_confirm_intent"
    else:
        verdict = "transition_table_sound"
    return state_result(
        verdict,
        states=len(states),
        unknown_targets=unknown_targets,
        unreachable_states=unreachable,
        terminal_states=terminal,
        self_transitions=self_moves,
    )
