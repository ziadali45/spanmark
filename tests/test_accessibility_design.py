"""Tests for accessibility design."""

import pytest

from spanmark.accessibility_design import ramp_compliance, tactile_paving_layout
from spanmark.errors import ValidationError


def test_ramp_compliance() -> None:
    result = ramp_compliance(
        rise_m=3.0,
        ramp_length_m=75.0,
        clear_width_m=2.5,
        landing_count=7,
    )
    assert result["gradient_share"] == 0.04
    assert result["state"] == "ramp_compliant"


def test_tactile_paving_layout() -> None:
    result = tactile_paving_layout(crossing_width_m=3.0, approach_count=4)
    assert result["tactile_area_m2"] == 9.6


def test_ramp_compliance_issues() -> None:
    steep = ramp_compliance(rise_m=3.0, ramp_length_m=40.0, clear_width_m=2.5, landing_count=7)
    assert steep["gradient_share"] == 0.075
    assert steep["issues"] == ["gradient_steeper_than_1_in_20"]
    assert steep["state"] == "ramp_non_compliant"
    narrow = ramp_compliance(rise_m=3.0, ramp_length_m=75.0, clear_width_m=1.5, landing_count=7)
    assert narrow["issues"] == ["clear_width_below_1_8m"]
    sparse = ramp_compliance(rise_m=3.0, ramp_length_m=75.0, clear_width_m=2.5, landing_count=2)
    assert sparse["landing_spacing_m"] == 25.0
    assert sparse["issues"] == ["landing_spacing_over_10m"]
    with pytest.raises(ValidationError, match="landing count"):
        ramp_compliance(rise_m=3.0, ramp_length_m=75.0, clear_width_m=2.5, landing_count=-1)


def test_tactile_paving_error() -> None:
    with pytest.raises(ValidationError, match="at least one approach"):
        tactile_paving_layout(crossing_width_m=3.0, approach_count=0)
