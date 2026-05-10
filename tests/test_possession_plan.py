"""Tests for possession critical path."""

from spanmark.possession_plan import PossessionTask, critical_path


def test_critical_path() -> None:
    result = critical_path(
        [
            PossessionTask(code="setup", duration_hours=1.0, crew_size=4),
            PossessionTask(code="jack", duration_hours=2.0, crew_size=6, predecessor="setup"),
            PossessionTask(code="swap", duration_hours=3.0, crew_size=6, predecessor="jack"),
            PossessionTask(code="inspect", duration_hours=1.5, crew_size=2, predecessor="setup"),
        ]
    )
    assert result["makespan_hours"] == 6.0
    assert result["task_finish_hours"]["inspect"] == 2.5
