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


def test_screening_bands() -> None:
    advised = screening_decision(
        deck_area_m2=500.0, in_protected_area=True, watercourse_crossing=False
    )
    assert advised["triggers"] == ["protected_area"]
    assert advised["state"] == "screening_opinion_advised"
    screened = screening_decision(
        deck_area_m2=500.0, in_protected_area=False, watercourse_crossing=False
    )
    assert screened["triggers"] == []
    assert screened["state"] == "screened_out"


def test_habitat_compensation_bands() -> None:
    major = habitat_compensation(habitat_lost_ha=10.0, habitat_quality=4.0)
    assert major["compensation_area_ha"] == 11.0
    assert major["state"] == "compensation_land_major_secure_early"
    material = habitat_compensation(habitat_lost_ha=2.0, habitat_quality=4.0)
    assert material["state"] == "compensation_land_material"
    minor = habitat_compensation(habitat_lost_ha=0.5, habitat_quality=4.0)
    assert minor["compensation_area_ha"] == 0.55
    assert minor["state"] == "compensation_land_minor"
