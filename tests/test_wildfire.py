from __future__ import annotations

import pytest

from spanmark import wildfire


def test_smoke_visibility_and_radiant_flux() -> None:
    assert wildfire.smoke_visibility_m(smoke_concentration_g_m3=0.01) == pytest.approx(97.8)
    assert wildfire.smoke_visibility_m(smoke_concentration_g_m3=0.001) == pytest.approx(978.0)
    assert wildfire.radiant_flux_kw_m2(
        fire_area_m2=10_000.0, distance_m=200.0, emissive_power_kw_m2=100.0
    ) == pytest.approx(7.371)


def test_wildfire_assessment_states() -> None:
    cooking = wildfire.wildfire_assessment(
        smoke_concentration_g_m3=0.01,
        fire_area_m2=10_000.0,
        distance_m=200.0,
        emissive_power_kw_m2=100.0,
        exposure_h=3.0,
    )
    assert cooking["state"] == "seal_damage_expected"
    assert cooking["heat_dose_kwh_m2"] == pytest.approx(22.11)
    smoked = wildfire.wildfire_assessment(
        smoke_concentration_g_m3=0.05,
        fire_area_m2=1_000.0,
        distance_m=2_000.0,
        emissive_power_kw_m2=100.0,
        exposure_h=1.0,
    )
    assert smoked["state"] == "smoke_closure"
    assert smoked["visibility_m"] == pytest.approx(19.6)
    clear = wildfire.wildfire_assessment(
        smoke_concentration_g_m3=0.001,
        fire_area_m2=1_000.0,
        distance_m=2_000.0,
        emissive_power_kw_m2=100.0,
        exposure_h=3.0,
    )
    assert clear["state"] == "fire_clear_of_crossing"
