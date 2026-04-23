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
