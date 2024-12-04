"""Suspension main cable screening."""

from __future__ import annotations

import pytest

from spanmark import suspension


def test_main_cable_tension() -> None:
    # Span 1000, sag 100, load 200: H=250000, V=100000.
    tension = suspension.main_cable_tension_kn(
        span_m=1000.0, sag_m=100.0, uniform_load_kn_per_m=200.0
    )
    assert tension == pytest.approx(269258.0, abs=5.0)


def test_cable_assessment_states() -> None:
    result = suspension.cable_assessment(
        span_m=1000.0,
        sag_m=100.0,
        uniform_load_kn_per_m=200.0,
        breaking_strength_kn=800000.0,
    )
    assert result["state"] == "acceptable"
    assert result["safety_factor"] == pytest.approx(2.97, abs=0.02)
    weak = suspension.cable_assessment(
        span_m=1000.0,
        sag_m=100.0,
        uniform_load_kn_per_m=200.0,
        breaking_strength_kn=500000.0,
    )
    assert weak["state"] == "cable_overstressed"
