"""Tests for minimum crew partitioning."""

from spanmark.crew_scheduling import CrewJob, minimum_crews


def test_minimum_crews() -> None:
    result = minimum_crews(
        jobs=[
            CrewJob(code="a", start_day=1, end_day=3),
            CrewJob(code="b", start_day=2, end_day=4),
            CrewJob(code="c", start_day=4, end_day=5),
            CrewJob(code="d", start_day=6, end_day=7),
        ]
    )
    assert result["crews_required"] == 2
    assert result["assignments"][0] == ["a", "c", "d"]
