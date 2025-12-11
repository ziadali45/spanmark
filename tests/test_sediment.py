"""Sediment screening: Shields mobility at the opening."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.sediment import sediment_assessment, sediment_trap_cleanout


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


def test_trap_cleanout_interval_workable() -> None:
    result = sediment_trap_cleanout(
        annual_sediment_tonnes=1_200.0,
        capture_share=0.75,
        trap_capacity_m3=4_500.0,
        bulk_density_t_m3=1.6,
        usable_capacity_share=0.8,
    )
    assert result["captured_volume_m3_per_year"] == 562.5
    assert result["passing_tonnes_per_year"] == 300.0
    assert result["cleanout_interval_years"] == 6.4
    assert result["state"] == "trap_interval_workable"


def test_trap_cleanout_frequent() -> None:
    result = sediment_trap_cleanout(
        annual_sediment_tonnes=1_200.0,
        capture_share=0.75,
        trap_capacity_m3=1_000.0,
        bulk_density_t_m3=1.6,
        usable_capacity_share=0.8,
    )
    assert result["cleanout_interval_years"] == 1.4222
    assert result["state"] == "cleanout_frequent_dredging_programme"


def test_trap_capturing_little_named_before_interval() -> None:
    result = sediment_trap_cleanout(
        annual_sediment_tonnes=1_200.0,
        capture_share=0.3,
        trap_capacity_m3=4_500.0,
        bulk_density_t_m3=1.6,
        usable_capacity_share=0.8,
    )
    assert result["cleanout_interval_years"] == 16.0
    assert result["state"] == "trap_captures_little_of_load"


def test_trap_density_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        sediment_trap_cleanout(
            annual_sediment_tonnes=1_200.0,
            capture_share=0.75,
            trap_capacity_m3=4_500.0,
            bulk_density_t_m3=4.0,
            usable_capacity_share=0.8,
        )
