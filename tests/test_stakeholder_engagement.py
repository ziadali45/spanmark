"""Tests for stakeholder engagement."""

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
