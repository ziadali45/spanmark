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


def test_peer_benchmark_worse_on_both_axes() -> None:
    result = comparison.peer_benchmark_gap(
        health_index=55.0,
        peer_median_health=72.0,
        risk_score=68.0,
        peer_median_risk=40.0,
        peer_count=24,
    )
    assert result["health_gap_points"] == -17.0
    assert result["risk_gap_points"] == 28.0
    assert result["state"] == "worse_than_peers_on_both_axes"


def test_peer_benchmark_in_line() -> None:
    result = comparison.peer_benchmark_gap(
        health_index=70.0,
        peer_median_health=72.0,
        risk_score=42.0,
        peer_median_risk=40.0,
        peer_count=24,
    )
    assert result["state"] == "in_line_with_peers"


def test_peer_benchmark_small_group_refused() -> None:
    result = comparison.peer_benchmark_gap(
        health_index=55.0,
        peer_median_health=72.0,
        risk_score=68.0,
        peer_median_risk=40.0,
        peer_count=3,
    )
    assert result["state"] == "peer_group_too_small_to_benchmark"
