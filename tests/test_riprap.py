"""Riprap scour armour sizing screening."""

from __future__ import annotations

import pytest

from spanmark import riprap
from spanmark.errors import ValidationError

_BASE = {
    "velocity_m_s": 3.0,
    "stone_density_kg_m3": 2_650.0,
    "water_density_kg_m3": 1_000.0,
    "placed_stone_mm": 500.0,
    "layer_thickness_mm": 1_000.0,
    "filter_stone_mm": 150.0,
    "apron_width_m": 12.0,
    "scour_depth_m": 4.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return riprap.riprap_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_required_stone_size() -> None:
    required = riprap.required_stone_mm(
        velocity_m_s=3.0, stone_density_kg_m3=2_650.0, water_density_kg_m3=1_000.0
    )
    assert required == 375.89


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["layer_diameters"] == 2.0
    assert answer["filter_ratio"] == 3.333
    assert answer["state"] == "acceptable"
    assert _assess(placed_stone_mm=300.0)["state"] == "stone_undersized"
    assert _assess(layer_thickness_mm=600.0)["state"] == "layer_too_thin"
    assert _assess(filter_stone_mm=50.0)["state"] == "filter_incompatible"
    assert _assess(apron_width_m=6.0)["state"] == "apron_too_narrow"


def test_riprap_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(velocity_m_s=0.0)
