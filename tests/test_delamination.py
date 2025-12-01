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


def test_delamination_growth_patch_programme() -> None:
    result = delamination.delamination_growth_forecast(
        hollow_area_m2=80.0,
        deck_area_m2=2_000.0,
        growth_share_per_year=0.1,
        survey_method="chain_drag",
        forecast_years=10.0,
        patch_cost_cents_per_m2=50_000,
    )
    assert result["detection_share"] == 0.8
    assert result["true_hollow_share"] == 0.05
    assert result["share_at_horizon"] == 0.1297
    assert result["breakout_area_now_m2"] == 130.0
    assert result["patch_cost_now_cents"] == 6_500_000
    assert result["state"] == "patch_programme_growing"


def test_delamination_true_share_at_replacement() -> None:
    result = delamination.delamination_growth_forecast(
        hollow_area_m2=400.0,
        deck_area_m2=2_000.0,
        growth_share_per_year=0.05,
        survey_method="impact_echo",
        forecast_years=5.0,
        patch_cost_cents_per_m2=50_000,
    )
    assert result["true_hollow_share"] == 0.2105
    assert result["state"] == "replacement_share_reached_in_horizon"
