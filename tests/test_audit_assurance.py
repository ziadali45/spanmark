"""Tests for audit assurance."""

import pytest

from spanmark.audit_assurance import action_closure, audit_opinion
from spanmark.errors import ValidationError


def test_audit_opinion() -> None:
    result = audit_opinion(critical_findings=0, major_findings=2, minor_findings=5)
    assert result["audit_opinion"] == "reasonable_assurance"
    assert result["total_findings"] == 7


def test_action_closure() -> None:
    result = action_closure(
        actions_due=50,
        actions_closed_on_time=42,
        actions_overdue=8,
    )
    assert result["state"] == "actions_overdue_escalate"
    assert result["on_time_share"] == 0.84


def test_audit_opinion_bands() -> None:
    none = audit_opinion(critical_findings=1, major_findings=0, minor_findings=0)
    assert none["audit_opinion"] == "no_assurance"
    assert none["total_findings"] == 1
    limited = audit_opinion(critical_findings=0, major_findings=5, minor_findings=0)
    assert limited["audit_opinion"] == "limited_assurance"
    substantial = audit_opinion(critical_findings=0, major_findings=0, minor_findings=5)
    assert substantial["audit_opinion"] == "substantial_assurance"
    assert substantial["state"] == "opinion_issued"


def test_action_closure_bands() -> None:
    lagging = action_closure(actions_due=50, actions_closed_on_time=30, actions_overdue=5)
    assert lagging["on_time_share"] == 0.6
    assert lagging["state"] == "action_closure_lagging"
    healthy = action_closure(actions_due=50, actions_closed_on_time=48, actions_overdue=2)
    assert healthy["on_time_share"] == 0.96
    assert healthy["state"] == "action_closure_healthy"
    with pytest.raises(ValidationError, match="cannot exceed due"):
        action_closure(actions_due=10, actions_closed_on_time=8, actions_overdue=5)
