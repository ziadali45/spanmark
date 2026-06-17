"""Tests for environmental assessment."""

from spanmark.environmental_assessment import habitat_compensation, screening_decision


def test_screening_decision() -> None:
    result = screening_decision(
        deck_area_m2=2000.0,
        in_protected_area=True,
        watercourse_crossing=True,
    )
    assert result["state"] == "full_assessment_required"
    assert len(result["triggers"]) == 3


def test_habitat_compensation() -> None:
    result = habitat_compensation(habitat_lost_ha=2.0, habitat_quality=4.0)
    assert result["biodiversity_units_lost"] == 8.0
    assert result["compensation_area_ha"] == 2.2
