"""Road geometry: stopping sight and curve radius."""

from __future__ import annotations

import pytest

from spanmark import geometry


def test_stopping_sight_distance_exact() -> None:
    # 72 km/h is 20 m/s: reaction 50 m, braking 400 / 6.8 m.
    assert geometry.stopping_sight_distance_m(72.0) == pytest.approx(50.0 + 400.0 / 6.8, abs=0.01)
    # A downgrade lengthens the stop.
    assert geometry.stopping_sight_distance_m(72.0, grade_pct=-6.0) > (
        geometry.stopping_sight_distance_m(72.0)
    )


def test_crest_sight_and_assessment() -> None:
    sight = geometry.crest_sight_distance_m(200.0, 4.0)
    assert sight > 150.0
    result = geometry.geometry_assessment(
        speed_kmh=72.0,
        grade_pct=0.0,
        crest_length_m=200.0,
        grade_change_pct=4.0,
        curve_radius_available_m=500.0,
        superelevation_pct=6.0,
        friction=0.15,
    )
    assert result["state"] == "acceptable"
    assert result["sight_margin_m"] > 0
    tight = geometry.geometry_assessment(
        speed_kmh=72.0,
        grade_pct=0.0,
        crest_length_m=40.0,
        grade_change_pct=10.0,
        curve_radius_available_m=100.0,
        superelevation_pct=0.0,
        friction=0.15,
    )
    assert tight["state"] == "sight_and_curve_deficient"


def test_curve_radius_banking_helps() -> None:
    flat = geometry.curve_radius_m(72.0, superelevation_pct=0.0, friction=0.15)
    banked = geometry.curve_radius_m(72.0, superelevation_pct=6.0, friction=0.15)
    assert flat == pytest.approx(400.0 / (9.81 * 0.15), abs=0.1)
    assert banked < flat
