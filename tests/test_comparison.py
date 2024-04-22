from __future__ import annotations

import pytest

from spanmark import comparison, demo
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR


def test_compare_demo_bridges(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    result = comparison.compare_bridges(store, [1, 2], as_of="2026-03-01")
    assert result["worst_health_code"] == "DEMO-001"
    assert result["highest_risk_code"] == "DEMO-002"
    assert result["total_replacement_cents"] == 437_000_000
    assert result["bridges"][0]["severity_2_open"] == 1


def test_compare_requires_distinct_pair(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    with pytest.raises(ValidationError):
        comparison.compare_bridges(store, [1], as_of="2026-03-01")
    with pytest.raises(ValidationError):
        comparison.compare_bridges(store, [1, 1], as_of="2026-03-01")
