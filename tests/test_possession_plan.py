"""Tests for possession critical path."""

import pytest

from spanmark.errors import ValidationError
from spanmark.possession_plan import PossessionTask, critical_path, window_fit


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


def test_critical_path_validation() -> None:
    with pytest.raises(ValidationError, match="code must not be blank"):
        PossessionTask(code=" ", duration_hours=1.0, crew_size=2)
    with pytest.raises(ValidationError, match="at least one task"):
        critical_path([])
    duplicate = [
        PossessionTask(code="a", duration_hours=1.0, crew_size=2),
        PossessionTask(code="a", duration_hours=2.0, crew_size=2),
    ]
    with pytest.raises(ValidationError, match="codes must be unique"):
        critical_path(duplicate)
    cycle = [
        PossessionTask(code="a", duration_hours=1.0, crew_size=2, predecessor="b"),
        PossessionTask(code="b", duration_hours=1.0, crew_size=2, predecessor="a"),
    ]
    with pytest.raises(ValidationError, match="predecessor cycle"):
        critical_path(cycle)
    unknown = [PossessionTask(code="a", duration_hours=1.0, crew_size=2, predecessor="ghost")]
    with pytest.raises(ValidationError, match="unknown predecessor"):
        critical_path(unknown)


def test_window_fit_bands() -> None:
    tasks = [PossessionTask(code="work", duration_hours=5.0, crew_size=4)]
    overrun = window_fit(tasks=tasks, window_hours=5.0)
    assert overrun["usable_hours"] == 4.25
    assert overrun["slack_hours"] == -0.75
    assert overrun["state"] == "possession_overruns_window"
    tight = window_fit(tasks=tasks, window_hours=6.5)
    assert tight["slack_hours"] == 0.525
    assert tight["state"] == "possession_fits_tightly"
    with pytest.raises(ValidationError, match="window positive"):
        window_fit(tasks=tasks, window_hours=0.0)
