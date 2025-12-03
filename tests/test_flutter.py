"""Flutter screening values."""

from __future__ import annotations

import pytest

from spanmark import flutter
from spanmark.errors import ValidationError


def test_frequency_ratio_and_critical_speed() -> None:
    assert flutter.frequency_ratio(torsional_hz=0.6, heave_hz=0.3) == 2.0
    critical = flutter.critical_wind_speed_m_s
    assert critical(torsional_hz=0.6, deck_width_m=25.0, ratio=2.0) == 96.129
    assert critical(torsional_hz=0.3, deck_width_m=20.0, ratio=1.0) == 0.0


def test_assessment_states() -> None:
    sound = flutter.flutter_assessment(
        torsional_hz=0.6, heave_hz=0.3, deck_width_m=25.0, design_wind_m_s=40.0
    )
    assert sound["state"] == "acceptable"
    assert sound["margin_ratio"] == 2.4032
    coupled = flutter.flutter_assessment(
        torsional_hz=0.35, heave_hz=0.3, deck_width_m=20.0, design_wind_m_s=40.0
    )
    assert coupled["state"] == "flutter_below_design_wind"
    assert coupled["critical_wind_m_s"] == 15.566


def test_validation() -> None:
    with pytest.raises(ValidationError):
        flutter.frequency_ratio(torsional_hz=0.0, heave_hz=0.3)


def test_flutter_upgrade_reaches_target() -> None:
    result = flutter.flutter_upgrade_assessment(
        torsional_hz=0.6,
        heave_hz=0.3,
        deck_width_m=20.0,
        design_wind_m_s=40.0,
        edge_treatment="edge_fairings",
        added_damping_share=0.0,
        target_margin_ratio=2.0,
    )
    assert result["treatment_gain"] == 1.25
    assert result["base_margin_ratio"] == 1.9226
    assert result["upgraded_margin_ratio"] == 2.4032
    assert result["state"] == "flutter_upgrade_reaches_target"


def test_flutter_upgrade_short_of_target() -> None:
    result = flutter.flutter_upgrade_assessment(
        torsional_hz=0.6,
        heave_hz=0.3,
        deck_width_m=20.0,
        design_wind_m_s=40.0,
        edge_treatment="guide_vanes",
        added_damping_share=0.0,
        target_margin_ratio=2.5,
    )
    assert result["state"] == "upgrade_short_of_target_margin"
