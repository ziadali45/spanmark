from __future__ import annotations

import pytest

from spanmark import delamination


def test_hollow_share_of_deck() -> None:
    share = delamination.hollow_share(hollow_area_m2=120.0, deck_area_m2=2_000.0)
    assert share == pytest.approx(0.06)
    capped = delamination.hollow_share(hollow_area_m2=3_000.0, deck_area_m2=2_000.0)
    assert capped == 1.0


def test_repair_area_grows_to_sound_edges() -> None:
    assert delamination.repair_area_m2(hollow_area_m2=120.0) == pytest.approx(156.0)


def test_delamination_assessment_states() -> None:
    def assess(hollow: float, spalls: int, years: float) -> dict[str, object]:
        return delamination.delamination_assessment(
            hollow_area_m2=hollow,
            deck_area_m2=2_000.0,
            spall_count=spalls,
            years_since_survey=years,
        )

    assert assess(120.0, 3, 1.0)["state"] == "spalling_repair_now"
    assert assess(600.0, 0, 1.0)["state"] == "deck_replacement_candidate"
    assert assess(120.0, 0, 1.0)["state"] == "programme_patch_repairs"
    assert assess(40.0, 0, 7.0)["state"] == "resurvey_due"
    assert assess(40.0, 0, 1.0)["state"] == "monitor"
