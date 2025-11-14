"""Modal mass screening values."""

from __future__ import annotations

import pytest

from spanmark import modal_mass
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    lively = modal_mass.modal_mass_assessment(
        natural_hz=2.0, modal_mass_kg=20_000.0, log_decrement=0.05, crowd_count=100.0
    )
    assert lively["state"] == "comfort_exceeded"
    assert lively["peak_acceleration_m_s2"] == 8.7965
    stiff = modal_mass.modal_mass_assessment(
        natural_hz=5.0, modal_mass_kg=80_000.0, log_decrement=0.05, crowd_count=100.0
    )
    assert stiff["state"] == "acceptable"
    assert stiff["in_walking_band"] is False


def test_validation() -> None:
    with pytest.raises(ValidationError):
        modal_mass.modal_mass_assessment(
            natural_hz=0.0, modal_mass_kg=20_000.0, log_decrement=0.05, crowd_count=100.0
        )


def test_tuned_mass_damper_workable() -> None:
    result = modal_mass.tuned_mass_damper(
        modal_mass_kg=50_000.0,
        natural_hz=2.0,
        mass_ratio=0.02,
        available_stroke_mm=100.0,
    )
    assert result["damper_mass_kg"] == 1_000.0
    assert result["damper_frequency_hz"] == 1.9608
    assert result["damper_damping_ratio"] == 0.0857
    assert result["required_stroke_mm"] == 35.355
    assert result["state"] == "tuned_mass_damper_workable"


def test_tuned_mass_damper_stroke_insufficient() -> None:
    result = modal_mass.tuned_mass_damper(
        modal_mass_kg=50_000.0,
        natural_hz=2.0,
        mass_ratio=0.02,
        available_stroke_mm=20.0,
    )
    assert result["state"] == "damper_stroke_insufficient"


def test_tuned_mass_damper_validation() -> None:
    with pytest.raises(ValidationError):
        modal_mass.tuned_mass_damper(
            modal_mass_kg=50_000.0,
            natural_hz=2.0,
            mass_ratio=0.5,
            available_stroke_mm=100.0,
        )
