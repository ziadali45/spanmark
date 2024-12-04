"""Pedestrian vibration: pacing bands, resonance, comfort."""

from __future__ import annotations

import pytest

from spanmark import pedestrian


def test_pacing_modal_mass_and_damper() -> None:
    assert pedestrian.pacing_frequency_hz(1.4, 0.7) == pytest.approx(2.0)
    assert pedestrian.modal_mass_kg(200_000.0, 0.5) == pytest.approx(100_000.0)
    assert pedestrian.tuned_mass_damper_kg(100_000.0, 0.02) == pytest.approx(2000.0)
    damped = pedestrian.effective_damping_ratio(0.005, 0.02)
    assert damped == pytest.approx(0.055, abs=0.005)


def test_resonant_acceleration_scales_with_crowd_and_damping() -> None:
    light = pedestrian.resonant_acceleration_m_s2(
        crowd_count=100,
        force_per_person_n=280.0,
        synchronisation_factor=0.3,
        modal_mass_kg_value=100_000.0,
        damping_ratio=0.01,
    )
    assert light == pytest.approx(4.2, abs=0.1)
    damped = pedestrian.resonant_acceleration_m_s2(
        crowd_count=100,
        force_per_person_n=280.0,
        synchronisation_factor=0.3,
        modal_mass_kg_value=100_000.0,
        damping_ratio=0.05,
    )
    assert damped == pytest.approx(light / 5.0, rel=0.02)


def _assess(
    *,
    vertical_frequency_hz: float = 2.0,
    lateral_frequency_hz: float = 1.8,
    crowd_count: int = 100,
    damping_ratio: float = 0.01,
) -> dict[str, object]:
    return pedestrian.pedestrian_assessment(
        vertical_frequency_hz=vertical_frequency_hz,
        lateral_frequency_hz=lateral_frequency_hz,
        deck_mass_kg=200_000.0,
        crowd_count=crowd_count,
        damping_ratio=damping_ratio,
    )


def test_pedestrian_assessment_states() -> None:
    assert _assess()["state"] == "comfort_alarm"
    assert _assess(damping_ratio=0.05)["state"] == "comfort_exceeded"
    assert _assess(crowd_count=5)["state"] == "resonance_possible_damped"
    stiff = _assess(vertical_frequency_hz=5.0, lateral_frequency_hz=3.0)
    assert stiff["state"] == "acceptable"
    lateral = _assess(lateral_frequency_hz=0.8)
    assert lateral["state"] == "lateral_synchronisation_risk"


def test_crowd_density_classes() -> None:
    result = pedestrian.crowd_density_assessment(
        deck_length_m=100.0, deck_width_m=4.0, people_count=200
    )
    assert result["density_per_m2"] == 0.5
    assert result["state"] == "comfortable"
    crush = pedestrian.crowd_density_assessment(
        deck_length_m=100.0, deck_width_m=4.0, people_count=1000
    )
    assert crush["state"] == "crush_risk"
