"""Maintained pile load test acceptance screening."""

from __future__ import annotations

import pytest

from spanmark import pile_test
from spanmark.errors import ValidationError

_BASE = {
    "diameter_mm": 900.0,
    "working_load_kn": 2_000.0,
    "test_load_kn": 4_000.0,
    "settlement_at_working_mm": 5.0,
    "settlement_at_test_mm": 15.0,
    "creep_start_mm": 13.0,
    "creep_end_mm": 14.0,
    "creep_time_ratio": 10.0,
    "residual_settlement_mm": 5.0,
    "length_m": 25.0,
    "area_mm2": 636_000.0,
    "modulus_gpa": 35.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return pile_test.pile_test_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_creep_rate_and_elastic_shortening() -> None:
    rate = pile_test.creep_rate_mm(
        settlement_start_mm=10.0, settlement_end_mm=13.0, time_ratio=100.0
    )
    assert rate == 1.5
    shortening = pile_test.elastic_shortening_mm(
        load_kn=3_000.0, length_m=25.0, area_mm2=636_000.0, modulus_gpa=35.0
    )
    assert shortening == 3.3693


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["proof_ratio"] == 2.0
    assert answer["soil_movement_mm"] == 10.5076
    assert answer["state"] == "acceptable"
    assert _assess(test_load_kn=2_500.0)["state"] == "test_load_insufficient"
    assert _assess(settlement_at_working_mm=15.0)["state"] == "working_settlement_high"
    assert _assess(creep_end_mm=17.0)["state"] == "creep_rate_high"
    assert _assess(residual_settlement_mm=10.0)["state"] == "residual_settlement_high"


def test_pile_test_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(diameter_mm=0.0)


_INTEGRITY = {
    "pile_length_m": 30.0,
    "reflection_depth_m": 30.0,
    "wave_speed_m_s": 4_000.0,
    "expected_wave_speed_m_s": 4_100.0,
    "impedance_change_share": 0.1,
}


def _integrity(**overrides: float) -> dict[str, object]:
    return pile_test.integrity_assessment(**{**_INTEGRITY, **overrides})  # type: ignore[arg-type]


def test_integrity_states() -> None:
    answer = _integrity()
    assert answer["depth_share"] == 1.0
    assert answer["state"] == "acceptable"
    assert _integrity(reflection_depth_m=35.0)["state"] == "reflection_beyond_toe"
    assert _integrity(wave_speed_m_s=3_000.0)["state"] == "wave_speed_low"
    necked = _integrity(reflection_depth_m=12.0, impedance_change_share=-0.5)
    assert necked["state"] == "section_loss_suspected"
    assert _integrity(impedance_change_share=0.7)["state"] == "bulge_suspected"
    with pytest.raises(ValidationError):
        _integrity(impedance_change_share=2.0)
