"""Snow on the deck: uniform load and parapet drift."""

from __future__ import annotations

import pytest

from spanmark import snow


def test_snow_load_exact() -> None:
    # 0.3 m at 300 kg/m3: 0.3*300*9.81/1000 = 0.8829 kN/m2.
    assert snow.snow_load_kn_per_m2(depth_m=0.3) == pytest.approx(0.8829, abs=0.001)
    assert snow.snow_load_kn_per_m2(depth_m=0.0) == 0.0


def test_salt_spread_and_winter_assessment() -> None:
    # 1 mm ice is 0.917 kg/m2; at 0 C salt melts 8x its mass.
    assert snow.salt_spread_g_per_m2(ice_thickness_mm=1.0, temperature_c=0.0) == pytest.approx(
        114.6, abs=0.5
    )
    colder = snow.salt_spread_g_per_m2(ice_thickness_mm=1.0, temperature_c=-6.0)
    assert colder > 200.0
    result = snow.winter_assessment(
        snow_depth_m=0.3,
        deck_area_m2=1000.0,
        ice_thickness_mm=1.0,
        temperature_c=0.0,
        salt_stock_kg=50.0,
    )
    assert result["state"] == "salt_shortage"
    assert result["total_snow_load_kn"] == pytest.approx(882.9, abs=1.0)


def test_drift_load_wedge() -> None:
    # Wedge 0.5*1*3 = 1.5 m2 at 450 kg/m3: 6.62 kN/m.
    assert snow.drift_load_kn_per_m(drift_height_m=1.0, drift_width_m=3.0) == pytest.approx(
        6.62, abs=0.01
    )
