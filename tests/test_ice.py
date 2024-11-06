"""Ice actions: floe impact, crushing thrust, abrasion."""

from __future__ import annotations

import pytest

from spanmark import ice


def test_floe_mass_and_impact_force() -> None:
    # 50 by 30 m of 0.6 m ice at 917 kg per cubic metre.
    assert ice.floe_mass_tonnes(50.0, 30.0, 0.6) == pytest.approx(825.3, abs=0.5)
    force = ice.impact_force_kn(
        floe_length_m=50.0,
        floe_width_m=30.0,
        ice_thickness_m=0.6,
        drift_velocity_m_s=2.0,
        stopping_distance_m=1.5,
    )
    # Half of 825 tonnes at 2 m/s is 1650 kJ over 1.5 m.
    assert force == pytest.approx(1100.0, abs=5.0)


def test_crushing_and_thermal_thrust() -> None:
    # 1500 kPa over a 4 m face of 0.6 m ice, halved by the nose.
    assert ice.crushing_force_kn(4.0, 0.6, 0.5) == pytest.approx(1800.0)
    thrust = ice.thermal_thrust_kn(
        ice_thickness_m=0.6, contact_length_m=4.0, temperature_rise_c=10.0
    )
    assert thrust == pytest.approx(1080.0)
    capped = ice.thermal_thrust_kn(
        ice_thickness_m=0.6, contact_length_m=4.0, temperature_rise_c=40.0
    )
    assert capped == pytest.approx(1920.0)


def _assess(
    *, pier_capacity_kn: float = 5000.0, abrasion_depth_mm: float = 10.0
) -> dict[str, object]:
    return ice.ice_assessment(
        pier_width_m=4.0,
        ice_thickness_m=0.6,
        nose_factor=0.5,
        pier_capacity_kn=pier_capacity_kn,
        abrasion_depth_mm=abrasion_depth_mm,
        concrete_strength_mpa=40.0,
        water_level_range_m=2.0,
    )


def test_ice_assessment_states() -> None:
    assessed = _assess()
    assert assessed["crushing_thrust_kn"] == pytest.approx(1800.0)
    assert assessed["state"] == "acceptable"
    assert _assess(pier_capacity_kn=1500.0)["state"] == "thrust_exceeds_capacity"
    assert _assess(pier_capacity_kn=2000.0)["state"] == "thrust_high"
    assert _assess(abrasion_depth_mm=45.0)["state"] == "abrasion_alert"
    assert _assess(abrasion_depth_mm=35.0)["state"] == "abrasion_watch"


def test_ice_accretion_load() -> None:
    load = ice.accretion_load_kn_per_m(cable_diameter_mm=200.0, ice_thickness_mm=25.0)
    # Annulus area pi*(0.125^2-0.1^2)=0.0177 m2 at 917 kg/m3.
    assert load == pytest.approx(0.159, abs=0.005)
    assert ice.accretion_load_kn_per_m(cable_diameter_mm=200.0, ice_thickness_mm=0.0) == 0.0
