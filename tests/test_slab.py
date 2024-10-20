"""Deck slab punching shear screening."""

from __future__ import annotations

import pytest

from spanmark import slab


def test_punching_capacity() -> None:
    capacity = slab.punching_capacity_kn(
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    # Stress 0.33*6=1.98 MPa around 2280 mm perimeter, 170 deep.
    assert capacity == pytest.approx(767.0, abs=5.0)


def test_wheel_load_states() -> None:
    heavy = slab.wheel_load_assessment(
        wheel_load_kn=800.0,
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    assert heavy["state"] == "punching_risk"
    light = slab.wheel_load_assessment(
        wheel_load_kn=100.0,
        slab_thickness_mm=200.0,
        concrete_strength_mpa=36.0,
        contact_width_mm=400.0,
        contact_length_mm=400.0,
    )
    assert light["state"] == "acceptable"
