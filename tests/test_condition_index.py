"""Tests for bridge health index."""

from spanmark.condition_index import ElementCondition, health_index


def test_health_index() -> None:
    result = health_index(
        elements=[
            ElementCondition(
                code="deck",
                quantity=100.0,
                good_share=0.7,
                fair_share=0.2,
                poor_share=0.08,
                severe_share=0.02,
            ),
            ElementCondition(
                code="bearings",
                quantity=8.0,
                good_share=0.5,
                fair_share=0.25,
                poor_share=0.25,
                severe_share=0.0,
                importance_weight=3.0,
            ),
        ]
    )
    assert 0.0 < result["health_index"] < 100.0
    assert result["elements_counted"] == 2
