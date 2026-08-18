"""Tests for continuous improvement."""

import pytest

from spanmark.continuous_improvement import defect_recurrence, lesson_implementation
from spanmark.errors import ValidationError


def test_defect_recurrence() -> None:
    result = defect_recurrence(
        total_defects=1000,
        repeat_defects=200,
        bridges_inspected=500,
    )
    assert result["recurrence_share"] == 0.2
    assert result["defects_per_bridge"] == 2.0


def test_lesson_implementation() -> None:
    result = lesson_implementation(
        lessons_identified=20,
        lessons_implemented=19,
        months_since_review=6.0,
    )
    assert result["implementation_rate"] == 0.95
    assert result["state"] == "lessons_embedded"


def test_defect_recurrence_bands() -> None:
    high = defect_recurrence(total_defects=1000, repeat_defects=400, bridges_inspected=500)
    assert high["recurrence_share"] == 0.4
    assert high["state"] == "recurrence_high_systemic_causes"
    moderate = defect_recurrence(total_defects=1000, repeat_defects=200, bridges_inspected=500)
    assert moderate["state"] == "recurrence_moderate"
    low = defect_recurrence(total_defects=1000, repeat_defects=100, bridges_inspected=500)
    assert low["recurrence_share"] == 0.1
    assert low["state"] == "recurrence_low_repairs_effective"
    with pytest.raises(ValidationError, match="repeat defects cannot exceed"):
        defect_recurrence(total_defects=100, repeat_defects=101, bridges_inspected=50)


def test_lesson_implementation_bands() -> None:
    partial = lesson_implementation(
        lessons_identified=20, lessons_implemented=14, months_since_review=6.0
    )
    assert partial["implementation_rate"] == 0.7
    assert partial["lessons_outstanding"] == 6
    assert partial["state"] == "lessons_partially_implemented"
    not_learned = lesson_implementation(
        lessons_identified=20, lessons_implemented=8, months_since_review=6.0
    )
    assert not_learned["implementation_rate"] == 0.4
    assert not_learned["state"] == "lessons_not_learned_escalate"
    with pytest.raises(ValidationError, match="implemented cannot exceed"):
        lesson_implementation(
            lessons_identified=10, lessons_implemented=11, months_since_review=6.0
        )
