"""Tests for continuous improvement."""

from spanmark.continuous_improvement import defect_recurrence, lesson_implementation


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
