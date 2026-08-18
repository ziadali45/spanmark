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


def test_survey_coverage_bands() -> None:
    two = survey_coverage(deck_area_m2=8000.0, flight_time_minutes=25.0)
    assert two["coverage_share_per_visit"] == 0.625
    assert two["visits_required"] == 2
    assert two["state"] == "two_visits_required"
    many = survey_coverage(deck_area_m2=20_000.0, flight_time_minutes=25.0)
    assert many["coverage_share_per_visit"] == 0.25
    assert many["visits_required"] == 5
    assert many["state"] == "multiple_visits_required"
    single = survey_coverage(deck_area_m2=5000.0, flight_time_minutes=25.0)
    assert single["state"] == "single_visit_coverage"


def test_crack_detection_bands() -> None:
    hairline = crack_detection_limit(standoff_distance_m=0.25)
    assert hairline["detectable_crack_mm"] == 0.25
    assert hairline["state"] == "hairline_cracks_detectable"
    structural = crack_detection_limit(standoff_distance_m=0.75)
    assert structural["detectable_crack_mm"] == 0.75
    assert structural["state"] == "structural_cracks_detectable"
