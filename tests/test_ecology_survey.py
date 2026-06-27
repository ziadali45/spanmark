"""Tests for ecology surveys."""

from spanmark.ecology_survey import bat_roost_potential, survey_season_window


def test_bat_roost_potential() -> None:
    result = bat_roost_potential(
        crevice_count=20,
        structure_age_years=100.0,
        near_water=True,
        previous_records=True,
    )
    assert result["potential_score"] == 1.0
    assert result["state"] == "high_roost_potential_full_surveys"


def test_survey_season_window() -> None:
    result = survey_season_window(species="bats", current_month=1)
    assert result["state"] == "survey_season_closed"
    assert result["months_until_open"] == 4
