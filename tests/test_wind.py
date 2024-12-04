"""Wind actions: pressure, shedding, lock-in, flutter screening."""

from __future__ import annotations

import pytest

from spanmark import wind
from spanmark.errors import ValidationError


def test_pressure_gust_and_deck_load() -> None:
    # Half of 1.225 times 30 squared.
    assert wind.dynamic_pressure_pa(30.0) == pytest.approx(551.25)
    assert wind.gust_speed_m_s(20.0, 1.4) == pytest.approx(28.0)
    # 551.25 Pa over a 3 m deep deck at drag coefficient 1.3.
    assert wind.deck_wind_load_kn_per_m(30.0, 3.0, 1.3) == pytest.approx(2.15, abs=0.01)
    with pytest.raises(ValidationError, match="gust_factor"):
        wind.gust_speed_m_s(20.0, 0.9)


def test_shedding_lock_in_and_scruton() -> None:
    assert wind.vortex_shedding_hz(20.0, 3.0) == pytest.approx(1.0)
    # A 0.5 Hz mode on a 3 m deep deck locks in at 10 m/s.
    assert wind.lock_in_speed_m_s(0.5, 3.0) == pytest.approx(10.0)
    heavy = wind.scruton_number(20_000.0, 0.05, 12.0)
    light = wind.scruton_number(5_000.0, 0.02, 12.0)
    assert heavy > light
    assert heavy == pytest.approx(5.67, abs=0.05)


def test_vehicle_overturning_grows_with_wind() -> None:
    calm = wind.vehicle_overturning_ratio(
        wind_speed_m_s=15.0,
        vehicle_height_m=4.0,
        vehicle_length_m=10.0,
        vehicle_mass_kg=8_000.0,
        track_width_m=2.0,
    )
    storm = wind.vehicle_overturning_ratio(
        wind_speed_m_s=35.0,
        vehicle_height_m=4.0,
        vehicle_length_m=10.0,
        vehicle_mass_kg=8_000.0,
        track_width_m=2.0,
    )
    assert calm < 0.2
    assert storm > 0.5
    assert storm == pytest.approx(calm * (35.0 / 15.0) ** 2, rel=0.02)


def _assess(
    *,
    natural_frequency_hz: float = 0.5,
    mass_per_m_kg: float = 20_000.0,
    log_decrement: float = 0.05,
    critical_flutter_speed_m_s: float = 90.0,
) -> dict[str, object]:
    return wind.wind_assessment(
        design_wind_speed_m_s=40.0,
        deck_depth_m=3.0,
        deck_width_m=12.0,
        drag_coefficient=1.3,
        natural_frequency_hz=natural_frequency_hz,
        mass_per_m_kg=mass_per_m_kg,
        log_decrement=log_decrement,
        critical_flutter_speed_m_s=critical_flutter_speed_m_s,
    )


def test_wind_assessment_states() -> None:
    # Lock-in at 10 m/s is inside the range and Scruton is low.
    assert _assess()["state"] == "vortex_lock_in_risk"
    damped = _assess(mass_per_m_kg=80_000.0, log_decrement=0.1)
    assert damped["state"] == "vortex_lock_in_damped"
    assert _assess(critical_flutter_speed_m_s=50.0)["state"] == "flutter_margin_low"
    stiff = _assess(natural_frequency_hz=3.0)
    assert stiff["state"] == "acceptable"
    assert stiff["flutter_margin"] == pytest.approx(2.25)
    assert stiff["lock_in_speed_m_s"] == pytest.approx(60.0)


def test_buffeting_gust_load() -> None:
    assert wind.turbulence_intensity(mean_speed_m_s=20.0, gust_speed_m_s_value=28.0) == 0.4
    result = wind.buffeting_assessment(
        mean_speed_m_s=20.0,
        gust_speed_m_s_value=28.0,
        deck_depth_m=3.0,
        drag_coefficient=1.3,
        design_load_kn_per_m=2.0,
    )
    # Gust pressure at 28 m/s over 3 m at Cd 1.3: about 1.87 kN/m.
    assert result["gust_load_kn_per_m"] == pytest.approx(1.87, abs=0.05)
    assert result["state"] == "gust_margin_low"


def test_traffic_restriction_bands() -> None:
    assert wind.traffic_restriction_assessment(gust_speed_m_s=15.0)["state"] == "open"
    restricted = wind.traffic_restriction_assessment(gust_speed_m_s=25.0)
    assert restricted["state"] == "restrict_high_sided"
    closed = wind.traffic_restriction_assessment(gust_speed_m_s=35.0)
    assert closed["state"] == "close_all_traffic"
