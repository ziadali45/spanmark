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


def test_curve_radius_banking_helps() -> None:
    flat = geometry.curve_radius_m(72.0, superelevation_pct=0.0, friction=0.15)
    banked = geometry.curve_radius_m(72.0, superelevation_pct=6.0, friction=0.15)
    assert flat == pytest.approx(400.0 / (9.81 * 0.15), abs=0.1)
    assert banked < flat
