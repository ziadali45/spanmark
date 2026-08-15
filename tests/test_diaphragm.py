"""Tests for diaphragm load distribution."""

import pytest

from spanmark.diaphragm import bracing_spacing_check, load_distribution
from spanmark.errors import ValidationError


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
    result = bracing_spacing_check(
        span_m=40.0,
        diaphragm_spacing_m=8.0,
        flange_width_mm=600.0,
        flange_thickness_mm=30.0,
    )
    assert result["diaphragms_required"] == 6
    assert result["flange_slenderness"] == 20.0
    assert result["state"] == "diaphragm_spacing_braces_flange"


def test_load_distribution_bands() -> None:
    highly = load_distribution(
        girder_count=4, girder_spacing_m=3.0, eccentric_load_kn=1200.0, eccentricity_m=3.0
    )
    assert highly["most_loaded_kn"] == 660.0
    assert highly["distribution_factor"] == 2.2
    assert highly["state"] == "load_distribution_highly_eccentric"
    balanced = load_distribution(
        girder_count=4, girder_spacing_m=3.0, eccentric_load_kn=1200.0, eccentricity_m=0.0
    )
    assert balanced["distribution_factor"] == 1.0
    assert balanced["state"] == "load_distribution_balanced"
    with pytest.raises(ValidationError, match="at least two girders"):
        load_distribution(
            girder_count=1, girder_spacing_m=3.0, eccentric_load_kn=1200.0, eccentricity_m=0.0
        )


def test_bracing_spacing_bands() -> None:
    wide = bracing_spacing_check(
        span_m=40.0, diaphragm_spacing_m=25.0, flange_width_mm=600.0, flange_thickness_mm=30.0
    )
    assert wide["brace_slenderness"] > 120.0
    assert wide["state"] == "diaphragm_spacing_too_wide_for_bracing"
    marginal = bracing_spacing_check(
        span_m=40.0, diaphragm_spacing_m=20.0, flange_width_mm=600.0, flange_thickness_mm=30.0
    )
    assert 80.0 < marginal["brace_slenderness"] < 120.0
    assert marginal["state"] == "diaphragm_spacing_marginal_bracing"
