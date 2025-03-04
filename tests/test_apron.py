"""Launch apron volume screening."""

from __future__ import annotations

import pytest

from spanmark import apron
from spanmark.errors import ValidationError

_BASE = {
    "scour_depth_m": 3.0,
    "stone_thickness_m": 0.8,
    "apron_volume_m3_per_m": 6.0,
    "apron_width_m": 8.0,
    "stone_size_mm": 600.0,
    "required_stone_mm": 500.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return apron.apron_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_required_volume() -> None:
    volume = apron.required_apron_volume_m3_per_m(scour_depth_m=3.0, stone_thickness_m=0.8)
    assert volume == 5.3666


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["required_volume_m3_per_m"] == 5.3666
    assert answer["state"] == "acceptable"
    assert _assess(apron_volume_m3_per_m=4.0)["state"] == "apron_volume_insufficient"
    assert _assess(stone_size_mm=400.0)["state"] == "stone_size_insufficient"
    assert _assess(apron_width_m=5.0)["state"] == "apron_width_insufficient"


def test_apron_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(scour_depth_m=0.0)


_FILTER = {
    "stone_d15_mm": 300.0,
    "filter_d85_mm": 40.0,
    "base_d85_mm": 10.0,
    "filter_thickness_mm": 600.0,
    "stone_size_mm": 500.0,
}


def _filter(**overrides: float) -> dict[str, object]:
    return apron.filter_layer_assessment(**{**_FILTER, **overrides})  # type: ignore[arg-type]


def test_filter_layer_states() -> None:
    answer = _filter()
    assert answer["retention_ratio"] == 4.0
    assert answer["state"] == "acceptable"
    assert _filter(filter_d85_mm=80.0)["state"] == "filter_retention_failed"
    assert _filter(stone_d15_mm=100.0)["state"] == "filter_permeability_low"
    assert _filter(filter_thickness_mm=300.0)["state"] == "filter_thickness_insufficient"
    with pytest.raises(ValidationError):
        _filter(base_d85_mm=0.0)
