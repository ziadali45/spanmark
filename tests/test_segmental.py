"""Tests for segmental erection stability."""

import pytest

from spanmark.errors import ValidationError
from spanmark.segmental import erection_stability, joint_shear_capacity


def test_erection_stability() -> None:
    result = erection_stability(
        cantilever_length_m=60.0,
        segment_weight_kn=800.0,
        segment_length_m=3.0,
        pier_table_capacity_knm=80_000.0,
    )
    assert result["unbalanced_moment_knm"] == 49_200.0
    assert result["segments_per_cantilever"] == 20
    assert result["state"] == "erection_balanced_within_capacity"


def test_joint_shear_capacity() -> None:
    result = joint_shear_capacity(
        joint_area_m2=8.0,
        key_area_share=0.1,
        concrete_strength_mpa=50.0,
        prestress_across_joint_kn=20_000.0,
    )
    assert result["key_capacity_kn"] == 8000.0
    assert result["friction_capacity_kn"] == 12_000.0
    assert result["total_capacity_kn"] == 20_000.0


def test_erection_stability_bands() -> None:
    exceeds = erection_stability(
        cantilever_length_m=60.0,
        segment_weight_kn=800.0,
        segment_length_m=3.0,
        pier_table_capacity_knm=40_000.0,
    )
    assert exceeds["utilisation"] == 1.23
    assert exceeds["state"] == "erection_unbalance_exceeds_pier_table"
    thin = erection_stability(
        cantilever_length_m=60.0,
        segment_weight_kn=800.0,
        segment_length_m=3.0,
        pier_table_capacity_knm=55_000.0,
    )
    assert 0.8 < thin["utilisation"] < 1.0
    assert thin["state"] == "erection_unbalance_margin_thin"
    with pytest.raises(ValidationError, match="unbalanced segments"):
        erection_stability(
            cantilever_length_m=60.0,
            segment_weight_kn=800.0,
            segment_length_m=3.0,
            pier_table_capacity_knm=80_000.0,
            unbalanced_segments=-1,
        )


def test_joint_shear_bands() -> None:
    sparse = joint_shear_capacity(
        joint_area_m2=8.0,
        key_area_share=0.02,
        concrete_strength_mpa=50.0,
        prestress_across_joint_kn=20_000.0,
    )
    assert sparse["key_capacity_kn"] == 1600.0
    assert sparse["state"] == "joint_keys_sparse_friction_reliant"
    engaged = joint_shear_capacity(
        joint_area_m2=8.0,
        key_area_share=0.1,
        concrete_strength_mpa=50.0,
        prestress_across_joint_kn=20_000.0,
    )
    assert engaged["state"] == "joint_shear_keys_engaged"
    with pytest.raises(ValidationError, match="key area share"):
        joint_shear_capacity(
            joint_area_m2=8.0,
            key_area_share=1.5,
            concrete_strength_mpa=50.0,
            prestress_across_joint_kn=20_000.0,
        )
