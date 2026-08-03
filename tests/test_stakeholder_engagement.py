"""Tests for stakeholder engagement."""

import pytest

from spanmark.errors import ValidationError
from spanmark.stakeholder_engagement import consultation_reach, support_balance


def test_consultation_reach() -> None:
    result = consultation_reach(
        households_notified=900,
        responses_received=180,
        affected_households=1000,
    )
    assert result["coverage_share"] == 0.9
    assert result["response_rate"] == 0.2
    assert result["state"] == "consultation_adequate"


def test_support_balance() -> None:
    result = support_balance(support_count=60, oppose_count=30, neutral_count=10)
    assert result["net_support"] == 0.3
    assert result["state"] == "support_clear_majority"


def test_consultation_reach_bands() -> None:
    incomplete = consultation_reach(
        households_notified=500, responses_received=100, affected_households=1000
    )
    assert incomplete["coverage_share"] == 0.5
    assert incomplete["state"] == "consultation_coverage_incomplete"
    thin = consultation_reach(
        households_notified=900, responses_received=10, affected_households=1000
    )
    assert thin["response_rate"] == 0.0111
    assert thin["state"] == "consultation_response_thin"


def test_support_balance_bands() -> None:
    opposition = support_balance(support_count=20, oppose_count=60, neutral_count=20)
    assert opposition["net_support"] == -0.4
    assert opposition["state"] == "opposition_clear_majority_redesign"
    contested = support_balance(support_count=45, oppose_count=40, neutral_count=15)
    assert contested["support_share"] == 0.45
    assert contested["oppose_share"] == 0.4
    assert contested["net_support"] == 0.05
    assert contested["state"] == "support_contested"
    with pytest.raises(ValidationError, match="must not be negative"):
        support_balance(support_count=-1, oppose_count=0)
    with pytest.raises(ValidationError, match="at least one response"):
        support_balance(support_count=0, oppose_count=0)
