"""Lightning protection: collection area and strike rate."""

from __future__ import annotations

import math

import pytest

from spanmark import lightning


def test_collection_area_geometry() -> None:
    # 100x10 footprint, 20 m tall: border 60 m.
    expected = 1000.0 + 2.0 * 60.0 * 110.0 + math.pi * 3600.0
    assert lightning.collection_area_m2(100.0, 10.0, 20.0) == pytest.approx(expected, abs=0.01)


def test_expected_strikes_scale_with_density() -> None:
    low = lightning.expected_strikes_per_year(
        length_m=100.0, width_m=10.0, height_m=20.0, ground_flash_density_per_km2=1.0
    )
    high = lightning.expected_strikes_per_year(
        length_m=100.0, width_m=10.0, height_m=20.0, ground_flash_density_per_km2=4.0
    )
    assert high == pytest.approx(4.0 * low, abs=0.001)
    assert low > 0


def test_earth_rods_and_assessment() -> None:
    single = lightning.earth_rod_resistance_ohm(
        soil_resistivity_ohm_m=100.0, rod_length_m=3.0, rod_diameter_m=0.02
    )
    # 100 / (2*pi*3) * (ln(1200) - 1) = 32.3 ohm.
    assert single == pytest.approx(32.3, abs=0.2)
    many = lightning.earth_rod_resistance_ohm(
        soil_resistivity_ohm_m=100.0, rod_length_m=3.0, rod_diameter_m=0.02, rod_count=8
    )
    assert many == pytest.approx(8.28, abs=0.05)
    result = lightning.lightning_assessment(
        length_m=500.0,
        width_m=20.0,
        height_m=80.0,
        ground_flash_density_per_km2=4.0,
        soil_resistivity_ohm_m=100.0,
        rod_length_m=3.0,
        rod_diameter_m=0.02,
        rod_count=1,
    )
    assert result["state"] == "earthing_inadequate"
