"""Foundation bearing and settlement screening."""

from __future__ import annotations

from spanmark import foundation


def test_bearing_pressure_with_eccentricity() -> None:
    centred = foundation.bearing_pressure_kpa(
        vertical_load_kn=10000.0, footing_length_m=10.0, footing_width_m=5.0
    )
    assert centred == 200.0
    eccentric = foundation.bearing_pressure_kpa(
        vertical_load_kn=10000.0,
        footing_length_m=10.0,
        footing_width_m=5.0,
        eccentricity_m=1.0,
    )
    assert eccentric == 320.0


def test_foundation_and_settlement_states() -> None:
    result = foundation.foundation_assessment(
        vertical_load_kn=10000.0,
        footing_length_m=10.0,
        footing_width_m=5.0,
        allowable_pressure_kpa=250.0,
    )
    assert result["state"] == "acceptable"
    settled = foundation.differential_settlement_assessment(
        settlement_a_mm=80.0, settlement_b_mm=20.0, span_m=40.0
    )
    assert settled["differential_mm"] == 60.0
    assert settled["state"] == "settlement_severe"
