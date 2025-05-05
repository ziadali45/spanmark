from __future__ import annotations

import pytest

from spanmark import icing


def test_accretion_and_ice_load_arithmetic() -> None:
    assert icing.accreted_thickness_mm(
        precipitation_mm_h=2.0, duration_h=10.0, collection_efficiency=0.5
    ) == pytest.approx(10.0)
    bare = icing.cable_ice_load_kn_m(cable_diameter_mm=200.0, ice_thickness_mm=0.0)
    iced = icing.cable_ice_load_kn_m(cable_diameter_mm=200.0, ice_thickness_mm=25.0)
    assert bare == 0.0
    assert iced == pytest.approx(0.1558, abs=0.001)


def test_accretion_assessment_states() -> None:
    mild = icing.accretion_assessment(
        cable_diameter_mm=200.0,
        precipitation_mm_h=0.5,
        duration_h=4.0,
        collection_efficiency=0.5,
        cable_dead_load_kn_m=2.0,
        height_above_deck_m=30.0,
        temperature_c=-3.0,
    )
    assert mild["state"] == "ice_acceptable"
    thaw = icing.accretion_assessment(
        cable_diameter_mm=200.0,
        precipitation_mm_h=2.0,
        duration_h=10.0,
        collection_efficiency=0.8,
        cable_dead_load_kn_m=2.0,
        height_above_deck_m=30.0,
        temperature_c=4.0,
    )
    assert thaw["state"] == "shedding_imminent"
    assert thaw["ice_thickness_mm"] == pytest.approx(16.0)


def test_deicing_assessment_states() -> None:
    adequate = icing.deicing_assessment(
        ice_thickness_mm=10.0, cable_length_m=100.0, heater_power_kw_m=0.5, melt_window_h=4.0
    )
    assert adequate["state"] == "deicing_adequate"
    undersized = icing.deicing_assessment(
        ice_thickness_mm=40.0, cable_length_m=100.0, heater_power_kw_m=0.05, melt_window_h=2.0
    )
    assert undersized["state"] == "heater_undersized"


def test_galloping_states() -> None:
    likely = icing.galloping_assessment(
        cable_diameter_mm=200.0,
        precipitation_mm_h=2.0,
        duration_h=10.0,
        collection_efficiency=0.8,
        wind_speed_m_s=15.0,
        scruton_number=5.0,
    )
    assert likely["state"] == "galloping_likely"
    dry = icing.galloping_assessment(
        cable_diameter_mm=200.0,
        precipitation_mm_h=0.0,
        duration_h=10.0,
        collection_efficiency=0.8,
        wind_speed_m_s=15.0,
        scruton_number=5.0,
    )
    assert dry["state"] == "no_ice_no_galloping"
