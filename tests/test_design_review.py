"""Tests for design review."""

from spanmark.design_review import check_category, comment_closure


def test_check_category() -> None:
    result = check_category(span_m=150.0, novel_structure=True, difficult_ground=True)
    assert result["check_category"] == 3


def test_comment_closure() -> None:
    result = comment_closure(comments_raised=100, comments_closed=95, critical_open=1)
    assert result["state"] == "critical_comments_open_approval_blocked"
    assert result["closure_rate"] == 0.95
