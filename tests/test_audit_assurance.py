"""Tests for audit assurance."""

from spanmark.audit_assurance import action_closure, audit_opinion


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
