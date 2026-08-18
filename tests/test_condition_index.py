"""Tests for bridge health index."""

import pytest

from spanmark.condition_index import ElementCondition, health_index
from spanmark.errors import ValidationError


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


def _element(good: float, fair: float, poor: float, severe: float) -> ElementCondition:
    return ElementCondition(
        code="deck",
        quantity=100.0,
        good_share=good,
        fair_share=fair,
        poor_share=poor,
        severe_share=severe,
    )


def test_health_index_bands() -> None:
    good = health_index(elements=[_element(1.0, 0.0, 0.0, 0.0)])
    assert good["health_index"] == 100.0
    assert good["state"] == "bridge_health_good"
    fair = health_index(elements=[_element(0.0, 1.0, 0.0, 0.0)])
    assert fair["health_index"] == 75.0
    assert fair["state"] == "bridge_health_fair"
    poor = health_index(elements=[_element(0.0, 0.5, 0.5, 0.0)])
    assert poor["health_index"] == 57.5
    assert poor["state"] == "bridge_health_poor"
    critical = health_index(elements=[_element(0.0, 0.0, 0.5, 0.5)])
    assert critical["health_index"] == 20.0
    assert critical["state"] == "bridge_health_critical"


def test_health_index_errors() -> None:
    with pytest.raises(ValidationError, match="shares must sum to one"):
        _element(0.5, 0.2, 0.1, 0.1)
    with pytest.raises(ValidationError, match="at least one element"):
        health_index(elements=[])
