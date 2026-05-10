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


def test_window_fit() -> None:
    from spanmark.possession_plan import window_fit

    tasks = [
        PossessionTask(code="setup", duration_hours=1.0, crew_size=4),
        PossessionTask(code="work", duration_hours=4.0, crew_size=6, predecessor="setup"),
    ]
    result = window_fit(tasks=tasks, window_hours=8.0)
    assert result["makespan_hours"] == 5.0
    assert result["state"] == "possession_fits_with_slack"
