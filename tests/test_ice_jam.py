from __future__ import annotations

import pytest

from spanmark import ice_jam


def test_jammed_depth_takes_the_greater_rise() -> None:
    assert ice_jam.jammed_depth_m(open_water_depth_m=4.0, jam_thickness_m=1.5) == 6.4
    assert ice_jam.jammed_depth_m(open_water_depth_m=2.0, jam_thickness_m=3.0) == 5.0


def test_floe_load_on_the_pier_face() -> None:
    load = ice_jam.floe_load_kn(floe_thickness_m=1.5, pier_width_m=3.0, current_m_s=2.0)
    assert load == pytest.approx(8.25)
    still = ice_jam.floe_load_kn(floe_thickness_m=1.5, pier_width_m=3.0, current_m_s=0.0)
    assert still == 0.0


def test_ice_jam_assessment_states() -> None:
    flooding = ice_jam.ice_jam_assessment(
        open_water_depth_m=4.0,
        jam_thickness_m=1.5,
        deck_soffit_height_m=7.0,
        pier_width_m=3.0,
        current_m_s=2.0,
    )
    assert flooding["state"] == "backwater_flooding"
    assert flooding["freeboard_m"] == pytest.approx(0.6)
    reaching = ice_jam.ice_jam_assessment(
        open_water_depth_m=4.0,
        jam_thickness_m=1.5,
        deck_soffit_height_m=6.0,
        pier_width_m=3.0,
        current_m_s=2.0,
    )
    assert reaching["state"] == "jam_reaches_deck"
    striking = ice_jam.ice_jam_assessment(
        open_water_depth_m=4.0,
        jam_thickness_m=1.5,
        deck_soffit_height_m=6.7,
        pier_width_m=3.0,
        current_m_s=2.0,
    )
    assert striking["state"] == "floes_strike_girders"
    clear = ice_jam.ice_jam_assessment(
        open_water_depth_m=2.0,
        jam_thickness_m=0.5,
        deck_soffit_height_m=6.0,
        pier_width_m=3.0,
        current_m_s=1.0,
    )
    assert clear["state"] == "jam_below_deck"
    assert clear["jammed_depth_m"] == pytest.approx(3.2)
