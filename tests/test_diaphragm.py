"""Tests for diaphragm load distribution."""

from spanmark.diaphragm import load_distribution


def test_load_distribution() -> None:
    result = load_distribution(
        girder_count=4,
        girder_spacing_m=3.0,
        eccentric_load_kn=1200.0,
        eccentricity_m=1.5,
    )
    assert result["girder_shares_kn"] == [120.0, 240.0, 360.0, 480.0]
    assert result["distribution_factor"] == 1.6
    assert result["state"] == "load_distribution_eccentric"


def test_bracing_spacing_check() -> None:
    from spanmark.diaphragm import bracing_spacing_check

    result = bracing_spacing_check(
        span_m=40.0,
        diaphragm_spacing_m=8.0,
        flange_width_mm=600.0,
        flange_thickness_mm=30.0,
    )
    assert result["diaphragms_required"] == 6
    assert result["flange_slenderness"] == 20.0
    assert result["state"] == "diaphragm_spacing_braces_flange"
