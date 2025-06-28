from __future__ import annotations

import pytest

from spanmark import expansive_clay


def test_heave_and_swell_pressure_arithmetic() -> None:
    assert expansive_clay.heave_mm(
        plasticity_index=40.0, active_depth_m=2.0, moisture_swing_pct=8.0
    ) == pytest.approx(64.0)
    assert expansive_clay.swell_pressure_kpa(
        plasticity_index=40.0, dry_density_t_m3=1.6
    ) == pytest.approx(204.8)


def test_expansive_clay_assessment_states() -> None:
    lifted = expansive_clay.expansive_clay_assessment(
        plasticity_index=40.0,
        active_depth_m=2.0,
        moisture_swing_pct=8.0,
        dry_density_t_m3=1.6,
        slab_weight_kpa=150.0,
    )
    assert lifted["state"] == "slab_lifted_and_cracked"
    assert lifted["pressure_margin_kpa"] == pytest.approx(-54.8)
    tolerable = expansive_clay.expansive_clay_assessment(
        plasticity_index=15.0,
        active_depth_m=1.5,
        moisture_swing_pct=4.0,
        dry_density_t_m3=1.5,
        slab_weight_kpa=150.0,
    )
    assert tolerable["state"] == "clay_tolerable"
    assert tolerable["heave_mm"] == pytest.approx(9.0)
    swelling = expansive_clay.expansive_clay_assessment(
        plasticity_index=45.0,
        active_depth_m=1.0,
        moisture_swing_pct=3.0,
        dry_density_t_m3=1.4,
        slab_weight_kpa=150.0,
    )
    assert swelling["state"] == "swell_lifts_slab"
