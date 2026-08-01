"""Tests for design review."""

import pytest

from spanmark.design_review import check_category, comment_closure
from spanmark.errors import ValidationError


def test_check_category() -> None:
    result = check_category(span_m=150.0, novel_structure=True, difficult_ground=True)
    assert result["check_category"] == 3


def test_comment_closure() -> None:
    result = comment_closure(comments_raised=100, comments_closed=95, critical_open=1)
    assert result["state"] == "critical_comments_open_approval_blocked"
    assert result["closure_rate"] == 0.95


def test_check_category_bands() -> None:
    long_span = check_category(span_m=150.0, novel_structure=False, difficult_ground=False)
    assert long_span["complexity_score"] == 2
    assert long_span["check_category"] == 2
    medium = check_category(span_m=50.0, novel_structure=False, difficult_ground=False)
    assert medium["complexity_score"] == 1
    assert medium["check_category"] == 1
    novel = check_category(span_m=20.0, novel_structure=True, difficult_ground=False)
    assert novel["complexity_score"] == 2
    assert novel["check_category"] == 2
    ground = check_category(span_m=20.0, novel_structure=False, difficult_ground=True)
    assert ground["complexity_score"] == 1
    assert ground["check_category"] == 1
    plain = check_category(span_m=20.0, novel_structure=False, difficult_ground=False)
    assert plain["complexity_score"] == 0
    assert plain["check_category"] == 0


def test_comment_closure_states() -> None:
    incomplete = comment_closure(comments_raised=100, comments_closed=80)
    assert incomplete["state"] == "comment_closure_incomplete"
    assert incomplete["comments_open"] == 20
    ready = comment_closure(comments_raised=100, comments_closed=95)
    assert ready["state"] == "comments_closed_approval_ready"
    none_raised = comment_closure(comments_raised=0, comments_closed=0)
    assert none_raised["closure_rate"] == 1.0
    with pytest.raises(ValidationError, match="cannot exceed"):
        comment_closure(comments_raised=10, comments_closed=11)
