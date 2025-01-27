"""Hanger replacement load transfer screening."""

from __future__ import annotations

import pytest

from spanmark import hanger
from spanmark.errors import ValidationError

_BASE = {
    "hanger_load_kn": 1_200.0,
    "temporary_share": 0.75,
    "neighbour_count": 2,
    "neighbour_load_kn": 1_100.0,
    "neighbour_capacity_kn": 1_600.0,
    "temporary_capacity_kn": 1_000.0,
    "deck_lift_mm": 8.0,
    "lift_limit_mm": 15.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return hanger.hanger_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_transferred_load() -> None:
    transferred = hanger.transferred_load_kn(
        hanger_load_kn=1_200.0, temporary_share=0.75, neighbour_count=2
    )
    assert transferred == 150.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["neighbour_total_kn"] == 1_250.0
    assert answer["state"] == "acceptable"
    assert _assess(neighbour_capacity_kn=1_200.0)["state"] == "neighbour_capacity_exceeded"
    assert _assess(temporary_capacity_kn=800.0)["state"] == "temporary_capacity_exceeded"
    assert _assess(deck_lift_mm=25.0)["state"] == "deck_lift_excessive"
    assert _assess(neighbour_capacity_kn=1_350.0)["state"] == "neighbour_share_high"


def test_hanger_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(neighbour_count=0)
