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


def test_hanger_removal_workable() -> None:
    result = suspension.hanger_removal_redistribution(
        hanger_load_kn=500.0,
        hanger_capacity_kn=1_000.0,
        hangers_removed=1,
        redistribution_share=0.8,
        deck_stiffness_factor=1.0,
    )
    assert result["shed_load_kn"] == 500.0
    assert result["neighbour_load_kn"] == 700.0
    assert result["neighbour_utilisation"] == 0.7
    assert result["state"] == "hanger_replacement_redistribution_workable"


def test_hanger_removal_overloads_neighbour() -> None:
    result = suspension.hanger_removal_redistribution(
        hanger_load_kn=500.0,
        hanger_capacity_kn=800.0,
        hangers_removed=2,
        redistribution_share=0.8,
        deck_stiffness_factor=1.0,
    )
    assert result["neighbour_load_kn"] == 900.0
    assert result["state"] == "neighbour_hanger_overloaded_during_replacement"
