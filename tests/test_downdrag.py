"""Negative skin friction drag load screening."""

from __future__ import annotations

import pytest

from spanmark import downdrag
from spanmark.errors import ValidationError

_BASE = {
    "diameter_m": 0.9,
    "settling_depth_m": 8.0,
    "unit_weight_kn_m3": 18.0,
    "beta": 0.25,
    "pile_length_m": 25.0,
    "toe_stiffness_ratio": 0.8,
    "working_load_kn": 2_000.0,
    "pile_capacity_kn": 4_000.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return downdrag.downdrag_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_drag_load_and_neutral_plane() -> None:
    drag = downdrag.drag_load_kn(
        diameter_m=0.9, settling_depth_m=8.0, unit_weight_kn_m3=18.0, beta=0.25
    )
    assert drag == 407.15
    plane = downdrag.neutral_plane_m(
        settling_depth_m=8.0, pile_length_m=25.0, toe_stiffness_ratio=0.8
    )
    assert plane == 7.2


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["total_load_kn"] == 2_407.15
    assert answer["state"] == "acceptable"
    assert _assess(pile_capacity_kn=2_400.0)["state"] == "pile_overloaded_with_drag"
    assert _assess(working_load_kn=1_000.0)["state"] == "drag_share_high"
    shallow = _assess(
        settling_depth_m=25.0, beta=0.05, working_load_kn=4_000.0, pile_capacity_kn=9_000.0
    )
    assert shallow["state"] == "no_bearing_layer_reached"


def test_downdrag_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(beta=2.0)


_SLIP = {
    "drag_load_kn": 800.0,
    "residual_share": 0.15,
    "coating_thickness_mm": 2.0,
    "soil_temperature_c": 12.0,
    "design_life_years": 75.0,
    "coating_life_years": 90.0,
}


def _slip(**overrides: float) -> dict[str, object]:
    return downdrag.slip_layer_assessment(**{**_SLIP, **overrides})  # type: ignore[arg-type]


def test_slip_layer_states() -> None:
    answer = _slip()
    assert answer["effective_drag_kn"] == 120.0
    assert answer["state"] == "acceptable"
    assert _slip(coating_life_years=40.0)["state"] == "coating_life_short"
    assert _slip(soil_temperature_c=0.0)["state"] == "coating_stiffened_cold"
    assert _slip(coating_thickness_mm=0.5)["state"] == "coating_too_thin"
    assert _slip(residual_share=0.5)["state"] == "residual_drag_high"
    with pytest.raises(ValidationError):
        _slip(residual_share=1.5)
