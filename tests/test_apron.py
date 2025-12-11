"""Launch apron volume screening."""

from __future__ import annotations

import pytest

from spanmark import apron
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "scour_depth_m": 3.0,
    "stone_thickness_m": 0.8,
    "apron_volume_m3_per_m": 6.0,
    "apron_width_m": 8.0,
    "stone_size_mm": 600.0,
    "required_stone_mm": 500.0,
}


_assess = assess_with(_BASE, apron.apron_assessment)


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


def test_launched_apron_holding() -> None:
    result = apron.launched_thickness(
        apron_volume_m3_per_m=5.0,
        observed_scour_depth_m=2.0,
        design_scour_depth_m=2.5,
        minimum_thickness_m=0.8,
        stone_loss_share=0.0,
    )
    assert result["slope_length_m"] == 4.4721
    assert result["launched_thickness_m"] == 1.118
    assert result["scour_to_design_ratio"] == 0.8
    assert result["state"] == "launched_apron_holding"


def test_launched_stone_too_thin() -> None:
    result = apron.launched_thickness(
        apron_volume_m3_per_m=5.0,
        observed_scour_depth_m=2.0,
        design_scour_depth_m=2.5,
        minimum_thickness_m=0.8,
        stone_loss_share=0.5,
    )
    assert result["remaining_volume_m3_per_m"] == 2.5
    assert result["launched_thickness_m"] == 0.559
    assert result["state"] == "launched_stone_too_thin_toe_bare"
