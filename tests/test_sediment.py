"""Sediment screening: Shields mobility at the opening."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.sediment import sediment_assessment


def test_mobile_bed() -> None:
    result = sediment_assessment(
        flow_depth_m=3.0,
        slope=0.001,
        grain_diameter_mm=20.0,
        opening_width_m=40.0,
        channel_width_m=80.0,
    )
    assert result["bed_shear_pa"] == 29.43
    assert result["critical_shear_pa"] == 15.215
    assert result["mobility_ratio"] == 1.9342
    assert result["state"] == "bed_mobile"


def test_deposition_risk() -> None:
    result = sediment_assessment(
        flow_depth_m=1.0,
        slope=0.0002,
        grain_diameter_mm=50.0,
        opening_width_m=40.0,
        channel_width_m=80.0,
    )
    assert result["mobility_ratio"] == 0.0516
    assert result["state"] == "deposition_risk"


def test_zero_slope_rejected() -> None:
    with pytest.raises(ValidationError):
        sediment_assessment(
            flow_depth_m=3.0,
            slope=0.0,
            grain_diameter_mm=20.0,
            opening_width_m=40.0,
            channel_width_m=80.0,
        )
