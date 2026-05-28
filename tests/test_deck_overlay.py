"""Tests for deck overlay assessment."""

from spanmark.deck_overlay import overlay_assessment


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
    from spanmark.deck_overlay import overlay_life_value

    result = overlay_life_value(
        overlay_cost_cents=20_000_000,
        deck_area_m2=1000.0,
        expected_life_years=15.0,
        alternative_cost_cents=60_000_000,
        alternative_life_years=25.0,
    )
    assert result["overlay_cents_per_m2_year"] == 1333.3333
    assert result["state"] == "overlay_good_value"
