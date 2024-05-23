from __future__ import annotations

import pytest

from spanmark import comparison, economics, inspection_cost, reports, risk
from spanmark.errors import NotFoundError
from spanmark.store import Store
from tests.conftest import make_bridge, make_element, make_span


def _seed_network(store: Store, count: int = 5) -> list[int]:
    ids = []
    for index in range(count):
        bridge = make_bridge(store, code=f"BR-10{index}", length_m=100.0 + 10 * index)
        make_element(store, make_span(store, bridge["id"])["id"])
        ids.append(int(bridge["id"]))
    return ids


def test_health_rows_match_single_bridge_health(store: Store) -> None:
    ids = _seed_network(store, 3)
    rows = reports.health_rows(store, ids)
    assert [row["bridge_id"] for row in rows] == ids
    for row in rows:
        single = reports.bridge_health(store, int(row["bridge_id"]))
        assert row["health_index"] == single["health_index"] == 97.0
        assert row["deterioration_cost"] == single["deterioration_cost"] == 3.0
    with pytest.raises(NotFoundError):
        reports.bridge_health(store, 9999)


def test_risk_ranking_uses_constant_queries(store: Store) -> None:
    _seed_network(store, 6)
    statements: list[str] = []
    store.conn.set_trace_callback(statements.append)
    try:
        ranked = risk.risk_ranking(store, as_of="2026-01-01")
    finally:
        store.conn.set_trace_callback(None)
    selects = [text for text in statements if text.lstrip().upper().startswith(("SELECT", "WITH"))]
    assert len(ranked) == 6
    assert len(selects) == 2
    assert all(row["risk_score"] == 23.0 for row in ranked)


def test_network_value_matches_sum_of_singles(store: Store) -> None:
    ids = _seed_network(store, 4)
    network = economics.network_value(store)
    singles = [economics.replacement_value(store, bridge_id) for bridge_id in ids]
    assert network["bridges"] == 4
    assert network["replacement_cents"] == sum(int(row["replacement_cents"]) for row in singles)
    assert network["depreciated_cents"] == sum(int(row["depreciated_cents"]) for row in singles)


def test_programme_cost_matches_sum_of_estimates(store: Store) -> None:
    ids = _seed_network(store, 3)
    programme = inspection_cost.programme_cost(store, kind="routine")
    estimates = [
        inspection_cost.estimate_inspection(store, bridge_id, kind="routine") for bridge_id in ids
    ]
    assert programme["bridges"] == 3
    assert programme["total_estimated_cents"] == sum(
        int(row["estimated_cents"]) for row in estimates
    )
    # Lengths 100/110/120 m at 250000 + 1500 per metre.
    assert programme["total_estimated_cents"] == 400_000 + 415_000 + 430_000


def test_compare_missing_bridge_is_not_found(store: Store) -> None:
    ids = _seed_network(store, 2)
    result = comparison.compare_bridges(store, ids, as_of="2026-01-01")
    assert [row["bridge_id"] for row in result["bridges"]] == ids
    with pytest.raises(NotFoundError):
        comparison.compare_bridges(store, [ids[0], 9999], as_of="2026-01-01")
