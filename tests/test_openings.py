from __future__ import annotations

from typing import Any

import pytest

from spanmark import openings
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _opening(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = dict(
        actor=ACTOR,
        bridge_id=bridge_id,
        opened_on="2026-01-01",
        vessel="MV Kestrel",
        direction="upstream",
        duration_minutes=12.0,
        delay_minutes=0.0,
        reason="scheduled",
        recorded_by="sam",
    )
    fields.update(overrides)
    return openings.record_opening(store, **fields)


def test_record_list_and_summarise_openings(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    _opening(store, bridge_id)
    _opening(
        store,
        bridge_id,
        opened_on="2026-01-02",
        vessel="MV Heron",
        direction="downstream",
        duration_minutes=18.0,
        delay_minutes=20.0,
        reason="emergency",
    )
    assert [row["vessel"] for row in openings.list_openings(store, bridge_id)] == [
        "MV Kestrel",
        "MV Heron",
    ]
    window = openings.list_openings(store, bridge_id, starts_on="2026-01-02", ends_on="2026-01-02")
    assert [row["vessel"] for row in window] == ["MV Heron"]
    summary = openings.opening_summary(store, bridge_id)
    assert summary["openings"] == 2
    assert summary["mean_duration_minutes"] == pytest.approx(15.0)
    assert summary["total_delay_minutes"] == pytest.approx(20.0)
    assert summary["delayed_openings"] == 1
    assert summary["by_reason"] == {"scheduled": 1, "emergency": 1}
    with pytest.raises(ValidationError):
        _opening(store, bridge_id, direction="sideways")
