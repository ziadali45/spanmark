"""Load distribution screening tests."""

from __future__ import annotations

from spanmark import distribution


def test_spacing_concentrates_load() -> None:
    narrow = distribution.girder_distribution_factor(
        girder_spacing_m=2.0, span_m=30.0, lanes_loaded=1
    )
    wide = distribution.girder_distribution_factor(
        girder_spacing_m=4.0, span_m=30.0, lanes_loaded=1
    )
    assert wide > narrow > 0


def test_distribution_assessment_and_strip() -> None:
    result = distribution.distribution_assessment(
        axle_load_kn=200.0,
        girder_spacing_m=3.0,
        span_m=30.0,
        lanes_loaded=2,
        girder_capacity_kn=500.0,
    )
    assert result["girder_load_kn"] < 200.0
    assert distribution.slab_strip_width_m(span_m=30.0, load_position_m=15.0) > 1.0


def test_crossbeam_sharing() -> None:
    result = distribution.crossbeam_share(girder_count=6, crossbeam_spacing_m=6.0, span_m=30.0)
    assert result["crossbeam_bays"] == 5.0
    assert result["sharing_share"] > 0.5
    sparse = distribution.crossbeam_share(girder_count=4, crossbeam_spacing_m=20.0, span_m=30.0)
    assert sparse["state"] == "crossbeams_too_sparse"
    assert sparse["crossbeam_bays"] == 1.5
    assert sparse["sharing_share"] < result["sharing_share"]
    assert result["state"] == "acceptable"
    assert result["sharing_share"] == 0.77
    assert sparse["sharing_share"] == 0.45
