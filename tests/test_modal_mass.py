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
