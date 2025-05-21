from __future__ import annotations

from spanmark import nesting


def test_season_overlap_counts_shared_days_only() -> None:
    assert nesting.season_overlap_days(works_start_day=50, works_duration_days=30) == 20
    assert nesting.season_overlap_days(works_start_day=300, works_duration_days=30) == 0
    assert nesting.season_overlap_days(works_start_day=230, works_duration_days=30) == 10


def test_earliest_clear_start_depends_on_duration() -> None:
    assert nesting.earliest_clear_start_day(works_duration_days=30) == 1
    assert nesting.earliest_clear_start_day(works_duration_days=90) == 240


def test_nesting_assessment_states() -> None:
    def assess(start: int, distance: float, nests: int) -> dict[str, object]:
        return nesting.nesting_assessment(
            works_start_day=start,
            works_duration_days=30,
            nest_distance_m=distance,
            active_nests=nests,
        )

    assert assess(100, 20.0, 2)["state"] == "active_nest_in_buffer"
    assert assess(100, 80.0, 2)["state"] == "survey_before_works"
    assert assess(300, 20.0, 1)["state"] == "nest_outside_season"
    assert assess(300, 80.0, 0)["state"] == "clear_to_work"
    assert assess(50, 80.0, 0)["season_overlap_days"] == 20
