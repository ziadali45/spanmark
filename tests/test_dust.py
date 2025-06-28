from __future__ import annotations

import pytest

from spanmark import dust
from spanmark.errors import ValidationError


def test_visibility_halves_as_concentration_doubles() -> None:
    assert dust.visibility_m(concentration_mg_m3=20.0) == pytest.approx(195.6)
    assert dust.visibility_m(concentration_mg_m3=40.0) == pytest.approx(97.8)
    assert dust.visibility_m(concentration_mg_m3=100.0) == pytest.approx(39.1)


def test_deposited_mass_over_the_deck() -> None:
    load = dust.deposited_kg(
        concentration_mg_m3=20.0,
        settling_m_s=0.01,
        duration_h=6.0,
        deck_area_m2=2_000.0,
    )
    assert load == pytest.approx(8.64)


def test_dust_assessment_states() -> None:
    restricted = dust.dust_assessment(
        concentration_mg_m3=20.0,
        settling_m_s=0.01,
        duration_h=6.0,
        deck_area_m2=2_000.0,
    )
    assert restricted["state"] == "restrict_speed"
    assert restricted["deposit_g_m2"] == pytest.approx(4.32)
    closed = dust.dust_assessment(
        concentration_mg_m3=100.0,
        settling_m_s=0.01,
        duration_h=6.0,
        deck_area_m2=2_000.0,
    )
    assert closed["state"] == "close_to_traffic"
    assert closed["deposited_kg"] == pytest.approx(43.2)
    light = dust.dust_assessment(
        concentration_mg_m3=5.0,
        settling_m_s=0.001,
        duration_h=2.0,
        deck_area_m2=2_000.0,
    )
    assert light["state"] == "dust_light"
    with pytest.raises(ValidationError):
        dust.visibility_m(concentration_mg_m3=0.0)
