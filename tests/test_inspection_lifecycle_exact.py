from __future__ import annotations

import pytest

from spanmark import inspections
from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_completion_derives_next_due_by_kind(store: Store) -> None:
    bridge = make_bridge(store)
    inspection = inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-01-10",
        due_on="2026-02-10",
    )
    inspections.start_inspection(store, actor=ACTOR, inspection_id=inspection["id"])
    completed = inspections.complete_inspection(
        store,
        actor=ACTOR,
        inspection_id=inspection["id"],
        completed_on="2026-01-31",
        condition=7,
    )
    assert completed["status"] == "completed"
    assert completed["next_due_on"] == "2028-01-31"
    with pytest.raises(StateError):
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on="2026-02-01",
            condition=7,
        )


def test_duplicate_open_inspection_refused(store: Store) -> None:
    bridge = make_bridge(store)
    inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="underwater",
        inspector="ivy",
        scheduled_on="2026-03-01",
        due_on="2026-04-01",
    )
    with pytest.raises(ValidationError, match="already exists"):
        inspections.schedule_inspection(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="underwater",
            inspector="sam",
            scheduled_on="2026-03-05",
            due_on="2026-04-05",
        )
    overdue = inspections.overdue_inspections(store, as_of="2026-04-11")
    assert len(overdue) == 1
    assert overdue[0]["days_overdue"] == 10
