"""Tests for segmental erection stability."""

from spanmark.segmental import erection_stability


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
    from spanmark.segmental import joint_shear_capacity

    result = joint_shear_capacity(
        joint_area_m2=8.0,
        key_area_share=0.1,
        concrete_strength_mpa=50.0,
        prestress_across_joint_kn=20_000.0,
    )
    assert result["key_capacity_kn"] == 8000.0
    assert result["friction_capacity_kn"] == 12_000.0
    assert result["total_capacity_kn"] == 20_000.0
