"""Snow on the deck: uniform load and parapet drift."""

from __future__ import annotations

import pytest

from spanmark import snow


def test_snow_load_exact() -> None:
    # 0.3 m at 300 kg/m3: 0.3*300*9.81/1000 = 0.8829 kN/m2.
    assert snow.snow_load_kn_per_m2(depth_m=0.3) == pytest.approx(0.8829, abs=0.001)
    assert snow.snow_load_kn_per_m2(depth_m=0.0) == 0.0


def test_drift_load_wedge() -> None:
    # Wedge 0.5*1*3 = 1.5 m2 at 450 kg/m3: 6.62 kN/m.
    assert snow.drift_load_kn_per_m(drift_height_m=1.0, drift_width_m=3.0) == pytest.approx(
        6.62, abs=0.01
    )
