"""Tests for deck waterproofing."""

import pytest

from spanmark.deck_waterproofing import drainage_capacity, membrane_remaining_life
from spanmark.errors import ValidationError


def test_membrane_remaining_life() -> None:
    result = membrane_remaining_life(
        membrane_age_years=10.0,
        design_life_years=25.0,
        defect_share=0.1,
    )
    assert result["effective_age_years"] == 12.0
    assert result["remaining_life_years"] == 13.0
    assert result["state"] == "membrane_serviceable"


def test_drainage_capacity() -> None:
    result = drainage_capacity(
        rainfall_mm_per_hour=50.0,
        deck_area_m2=3600.0,
        gully_count=12,
    )
    assert result["runoff_litres_per_second"] == 50.0
    assert result["state"] == "drainage_margin_thin"


def test_membrane_life_bands() -> None:
    expired = membrane_remaining_life(
        membrane_age_years=20.0, design_life_years=25.0, defect_share=0.5
    )
    assert expired["effective_age_years"] == 40.0
    assert expired["remaining_life_years"] == 0.0
    assert expired["state"] == "membrane_life_expired_renew"
    renewal = membrane_remaining_life(
        membrane_age_years=20.0, design_life_years=25.0, defect_share=0.1
    )
    assert renewal["remaining_life_years"] == 1.0
    assert renewal["state"] == "membrane_renewal_due_with_resurfacing"
    with pytest.raises(ValidationError, match=r"shares must be in"):
        membrane_remaining_life(membrane_age_years=10.0, design_life_years=25.0, defect_share=1.5)


def test_drainage_capacity_bands() -> None:
    exceeded = drainage_capacity(rainfall_mm_per_hour=50.0, deck_area_m2=3600.0, gully_count=6)
    assert exceeded["drainage_utilisation"] == 1.6667
    assert exceeded["gullies_required"] == 11
    assert exceeded["state"] == "drainage_capacity_exceeded_ponding"
    adequate = drainage_capacity(rainfall_mm_per_hour=50.0, deck_area_m2=3600.0, gully_count=20)
    assert adequate["drainage_utilisation"] == 0.5
    assert adequate["state"] == "drainage_adequate"
    with pytest.raises(ValidationError, match="at least one gully"):
        drainage_capacity(rainfall_mm_per_hour=50.0, deck_area_m2=3600.0, gully_count=0)
