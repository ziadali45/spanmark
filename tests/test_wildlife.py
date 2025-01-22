"""Wildlife crossing openness screening."""

from __future__ import annotations

import pytest

from spanmark import wildlife
from spanmark.errors import ValidationError

_BASE = {
    "width_m": 12.0,
    "height_m": 5.0,
    "length_m": 40.0,
    "dry_path_width_m": 3.0,
    "flood_depth_m": 0.5,
    "fence_share": 0.95,
    "cover_share": 0.6,
}


def _assess(**overrides: float) -> dict[str, object]:
    return wildlife.wildlife_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_openness_ratio() -> None:
    ratio = wildlife.openness_ratio(width_m=12.0, height_m=5.0, length_m=40.0)
    assert ratio == 1.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["openness_ratio"] == 1.5
    assert answer["state"] == "acceptable"
    assert _assess(length_m=100.0)["state"] == "openness_too_low"
    assert _assess(flood_depth_m=5.0)["state"] == "structure_flooded"
    assert _assess(dry_path_width_m=0.5)["state"] == "no_dry_path"
    assert _assess(fence_share=0.5)["state"] == "fencing_incomplete"
    assert _assess(cover_share=0.1)["state"] == "entrance_cover_sparse"


def test_wildlife_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(fence_share=1.5)
