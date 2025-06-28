from __future__ import annotations

import pytest

from spanmark import birds


def test_season_overlap_counts_shared_days_only() -> None:
    assert birds.season_overlap_days(works_start_day=50, works_duration_days=30) == 20
    assert birds.season_overlap_days(works_start_day=300, works_duration_days=30) == 0
    assert birds.season_overlap_days(works_start_day=230, works_duration_days=30) == 10


def test_earliest_clear_start_depends_on_duration() -> None:
    assert birds.earliest_clear_start_day(works_duration_days=30) == 1
    assert birds.earliest_clear_start_day(works_duration_days=90) == 240


def test_nesting_assessment_states() -> None:
    def assess(start: int, distance: float, nests: int) -> dict[str, object]:
        return birds.nesting_assessment(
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


def test_deposit_grows_with_flock_and_days() -> None:
    deposit = birds.deposit_kg_per_m2(birds=100, days_since_wash=100.0, roost_area_m2=50.0)
    assert deposit == pytest.approx(2.4)
    assert birds.deposit_kg_per_m2(birds=0, days_since_wash=100.0, roost_area_m2=50.0) == 0.0


def test_wash_interval_from_damp_film_mass() -> None:
    assert birds.wash_interval_days(birds=100, roost_area_m2=50.0) == pytest.approx(83.3)
    assert birds.wash_interval_days(birds=0, roost_area_m2=50.0) == 365.0


def test_guano_assessment_states() -> None:
    def assess(flock: int, days: float, paint_age: float) -> dict[str, object]:
        return birds.guano_assessment(
            birds=flock,
            days_since_wash=days,
            roost_area_m2=50.0,
            paint_age_years=paint_age,
        )

    assert assess(100, 100.0, 20.0)["state"] == "acid_on_old_paint"
    assert assess(100, 100.0, 5.0)["state"] == "damp_film_established"
    assert assess(10, 100.0, 5.0)["state"] == "wash_overdue"
    assert assess(10, 10.0, 5.0)["state"] == "roost_tolerable"
