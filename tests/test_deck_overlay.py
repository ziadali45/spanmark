"""Tests for deck overlay assessment."""

import pytest

from spanmark.deck_overlay import overlay_assessment, overlay_life_value
from spanmark.errors import ValidationError


def test_overlay_assessment() -> None:
    result = overlay_assessment(
        overlay_thickness_mm=60.0,
        milling_depth_mm=40.0,
        deck_area_m2=1000.0,
    )
    assert result["net_thickness_mm"] == 20.0
    assert result["added_mass_t"] == 48.0
    assert result["remaining_kerb_reveal_mm"] == 130.0
    assert result["state"] == "overlay_within_envelope"


def test_overlay_excessive() -> None:
    result = overlay_assessment(
        overlay_thickness_mm=100.0,
        milling_depth_mm=0.0,
        deck_area_m2=1000.0,
    )
    assert result["state"] == "overlay_added_load_excessive"


def test_overlay_life_value() -> None:
    result = overlay_life_value(
        overlay_cost_cents=20_000_000,
        deck_area_m2=1000.0,
        expected_life_years=15.0,
        alternative_cost_cents=60_000_000,
        alternative_life_years=25.0,
    )
    assert result["overlay_cents_per_m2_year"] == 1333.3333
    assert result["state"] == "overlay_good_value"


def test_overlay_kerb_and_errors() -> None:
    low = overlay_assessment(
        overlay_thickness_mm=60.0, milling_depth_mm=20.0, deck_area_m2=1000.0, kerb_reveal_mm=100.0
    )
    assert low["remaining_kerb_reveal_mm"] == 60.0
    assert low["state"] == "kerb_reveal_too_low_after_overlay"
    with pytest.raises(ValidationError, match="milling depth"):
        overlay_assessment(overlay_thickness_mm=60.0, milling_depth_mm=-1.0, deck_area_m2=1000.0)
    with pytest.raises(ValidationError, match="kerb reveal"):
        overlay_assessment(
            overlay_thickness_mm=60.0,
            milling_depth_mm=20.0,
            deck_area_m2=1000.0,
            kerb_reveal_mm=-1.0,
        )


def test_overlay_life_value_bands() -> None:
    dearer = overlay_life_value(
        overlay_cost_cents=40_000_000,
        deck_area_m2=1000.0,
        expected_life_years=15.0,
        alternative_cost_cents=60_000_000,
        alternative_life_years=25.0,
    )
    assert dearer["overlay_cents_per_m2_year"] == 2666.6667
    assert dearer["state"] == "overlay_dearer_per_year_than_alternative"
    short = overlay_life_value(
        overlay_cost_cents=10_000_000,
        deck_area_m2=1000.0,
        expected_life_years=5.0,
        alternative_cost_cents=60_000_000,
        alternative_life_years=25.0,
    )
    assert short["overlay_cents_per_m2_year"] == 2000.0
    assert short["state"] == "overlay_life_short"
