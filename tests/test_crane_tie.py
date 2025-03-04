"""Tower crane tie force screening."""

from __future__ import annotations

import pytest

from spanmark import crane_tie
from spanmark.errors import ValidationError

_BASE = {
    "overturning_moment_knm": 4_000.0,
    "tie_spacing_m": 20.0,
    "wind_share": 0.25,
    "anchor_capacity_kn": 400.0,
    "free_height_m": 30.0,
    "free_height_limit_m": 40.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return crane_tie.crane_tie_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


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
