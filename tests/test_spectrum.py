"""Seismic response spectrum screening."""

from __future__ import annotations

import pytest

from spanmark import spectrum


def test_spectrum_shape() -> None:
    assert spectrum.spectral_acceleration_g(period_s=0.3, peak_ground_g=0.2) == 0.5
    assert spectrum.spectral_acceleration_g(period_s=1.0, peak_ground_g=0.2) == 0.25
    assert spectrum.spectral_acceleration_g(period_s=0.0, peak_ground_g=0.2) == 0.2


def test_pier_demand_and_unseating() -> None:
    result = spectrum.pier_demand_assessment(
        period_s=1.0, peak_ground_g=0.2, pier_mass_t=1000.0, seat_width_mm=500.0
    )
    assert result["base_shear_kn"] == pytest.approx(2452.5, abs=1.0)
    # 0.25g at 1 s: displacement about 62 mm.
    assert result["displacement_mm"] == pytest.approx(62.1, abs=1.0)
    assert result["state"] == "acceptable"
    narrow = spectrum.pier_demand_assessment(
        period_s=1.0, peak_ground_g=0.2, pier_mass_t=1000.0, seat_width_mm=50.0
    )
    assert narrow["state"] == "unseating_risk"
