"""Tower crane tie force screening."""

from __future__ import annotations

import pytest

from spanmark import crane_tie
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "overturning_moment_knm": 4_000.0,
    "tie_spacing_m": 20.0,
    "wind_share": 0.25,
    "anchor_capacity_kn": 400.0,
    "free_height_m": 30.0,
    "free_height_limit_m": 40.0,
}


_assess = assess_with(_BASE, crane_tie.crane_tie_assessment)


def test_tie_force() -> None:
    force = crane_tie.tie_force_kn(
        overturning_moment_knm=4_000.0, tie_spacing_m=20.0, wind_share=0.25
    )
    assert force == 250.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["tie_force_kn"] == 250.0
    assert answer["state"] == "acceptable"
    assert _assess(anchor_capacity_kn=200.0)["state"] == "anchor_capacity_exceeded"
    assert _assess(free_height_m=50.0)["state"] == "free_height_exceeded"
    assert _assess(anchor_capacity_kn=300.0)["state"] == "tie_force_share_high"


def test_crane_tie_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(wind_share=1.5)


def test_anchor_group_load_workable() -> None:
    result = crane_tie.anchor_group_load(
        tie_force_kn=400.0,
        anchors_in_group=8,
        eccentricity_share=0.25,
        anchor_capacity_kn=100.0,
        proof_tested_share=0.5,
    )
    assert result["mean_anchor_load_kn"] == 50.0
    assert result["peak_anchor_load_kn"] == 62.5
    assert result["peak_utilisation"] == 0.625
    assert result["state"] == "anchor_group_load_workable"


def test_anchor_group_peak_beyond_capacity() -> None:
    result = crane_tie.anchor_group_load(
        tie_force_kn=800.0,
        anchors_in_group=8,
        eccentricity_share=0.25,
        anchor_capacity_kn=100.0,
        proof_tested_share=0.5,
    )
    assert result["peak_anchor_load_kn"] == 125.0
    assert result["state"] == "peak_anchor_beyond_capacity"


def test_anchor_group_validation() -> None:
    with pytest.raises(ValidationError):
        crane_tie.anchor_group_load(
            tie_force_kn=400.0,
            anchors_in_group=8,
            eccentricity_share=1.5,
            anchor_capacity_kn=100.0,
            proof_tested_share=0.5,
        )
