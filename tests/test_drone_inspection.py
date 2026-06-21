"""Tests for drone inspection."""

from spanmark.drone_inspection import crack_detection_limit, survey_coverage


def test_survey_coverage() -> None:
    result = survey_coverage(deck_area_m2=5000.0, flight_time_minutes=25.0)
    assert result["coverage_share_per_visit"] == 1.0
    assert result["visits_required"] == 1


def test_crack_detection_limit() -> None:
    result = crack_detection_limit(standoff_distance_m=5.0)
    assert result["detectable_crack_mm"] == 5.0
    assert result["state"] == "only_wide_cracks_detectable_fly_closer"
