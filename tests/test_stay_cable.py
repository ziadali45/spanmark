"""Tests for stay cable tension."""

import pytest

from spanmark.errors import ValidationError
from spanmark.stay_cable import stay_tension, vibration_screening


def test_stay_tension() -> None:
    result = stay_tension(
        deck_load_kn_per_m=120.0,
        stay_spacing_m=10.0,
        stay_angle_deg=30.0,
        cable_area_mm2=5000.0,
    )
    assert result["tension_kn"] == 2400.0
    assert result["utilisation"] == 0.2712
    assert result["state"] == "stay_tension_adequate"


def test_stay_tension_flat() -> None:
    result = stay_tension(
        deck_load_kn_per_m=120.0,
        stay_spacing_m=10.0,
        stay_angle_deg=15.0,
        cable_area_mm2=9000.0,
    )
    assert result["state"] == "stay_angle_flat_sag_sensitive"


def test_vibration_screening() -> None:
    result = vibration_screening(
        stay_length_m=150.0,
        tension_kn=3000.0,
        mass_per_metre_kg=60.0,
        damping_ratio=0.0003,
    )
    assert result["state"] == "stay_vibration_mitigation_required"
    assert result["fundamental_frequency_hz"] == 0.7454


def test_stay_tension_bands() -> None:
    over = stay_tension(
        deck_load_kn_per_m=120.0, stay_spacing_m=10.0, stay_angle_deg=30.0, cable_area_mm2=2000.0
    )
    assert over["tension_kn"] == 2400.0
    assert over["utilisation"] > 0.45
    assert over["state"] == "stay_utilisation_above_service_limit"
    with pytest.raises(ValidationError, match="stay angle"):
        stay_tension(
            deck_load_kn_per_m=120.0,
            stay_spacing_m=10.0,
            stay_angle_deg=95.0,
            cable_area_mm2=5000.0,
        )


def test_vibration_screening_bands() -> None:
    watch = vibration_screening(
        stay_length_m=150.0, tension_kn=3000.0, mass_per_metre_kg=60.0, damping_ratio=0.0005
    )
    assert 10.0 < watch["scruton_number"] < 20.0
    assert watch["state"] == "stay_vibration_watch"
    unlikely = vibration_screening(
        stay_length_m=150.0, tension_kn=3000.0, mass_per_metre_kg=60.0, damping_ratio=0.001
    )
    assert unlikely["scruton_number"] > 20.0
    assert unlikely["state"] == "stay_vibration_unlikely"
