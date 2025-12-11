from __future__ import annotations

import pytest

from spanmark import demo, inspection_cost
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_estimate_scales_with_length(store: Store) -> None:
    bridge = make_bridge(store)
    estimate = inspection_cost.estimate_inspection(store, bridge["id"], kind="routine")
    assert estimate["base_cents"] == 250_000
    assert estimate["per_metre_cents"] == 1_500
    assert estimate["estimated_cents"] == 250_000 + round(1_500 * float(bridge["length_m"]))


def test_programme_cost_totals_demo(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    programme = inspection_cost.programme_cost(store, kind="in_depth")
    assert programme["bridges"] == 2
    assert programme["total_estimated_cents"] == sum(
        item["estimated_cents"] for item in programme["items"]
    )
    assert programme["items"][0]["bridge_code"] == "DEMO-001"


def test_unknown_kind_refused(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError):
        inspection_cost.estimate_inspection(store, bridge["id"], kind="principal")
    with pytest.raises(ValidationError):
        inspection_cost.programme_cost(store, kind="scour")


def test_rate_card_age_market_above_card() -> None:
    result = inspection_cost.rate_card_age(
        years_since_rate_review=3.0,
        inflation_since_review_share=0.12,
        actual_to_estimated_ratio=1.4,
        kinds_priced_share=1.0,
    )
    assert result["implied_uplift_share"] == 0.4
    assert result["state"] == "market_prices_above_rate_card"


def test_access_cost_share_bundling() -> None:
    result = inspection_cost.access_cost_share(
        inspection_cost_cents=20_000_000,
        access_cost_cents=40_000_000,
        traffic_management_cents=20_000_000,
        findings_value_cents=50_000_000,
        repeat_access_share=0.5,
    )
    assert result["access_and_traffic_share"] == 0.75
    assert result["state"] == "repeat_access_bundling_opportunity"


def test_inspection_value_ratio_invisible() -> None:
    result = inspection_cost.inspection_value_ratio(
        inspection_spend_cents=10_000_000,
        defects_found_value_cents=5_000_000,
        failures_avoided_value_cents=40_000_000,
        bridges_inspected=180,
        bridges_total=200,
    )
    assert result["value_to_spend_ratio"] == 4.5
    assert result["state"] == "value_mostly_invisible_failures_avoided"
