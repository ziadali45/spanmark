"""Pile group screening values."""

from __future__ import annotations

import pytest

from spanmark import pile_group
from spanmark.errors import ValidationError

_BASE = {
    "pile_count": 12.0,
    "rows": 3.0,
    "columns": 4.0,
    "spacing_diameters": 3.0,
    "vertical_load_kn": 12_000.0,
    "moment_knm": 6_000.0,
    "group_width_m": 9.0,
    "single_capacity_kn": 2_000.0,
}


def test_efficiency() -> None:
    efficiency = pile_group.group_efficiency
    assert efficiency(rows=3.0, columns=4.0, spacing_diameters=3.0) == 0.7098


def test_assessment_states() -> None:
    sound = pile_group.pile_group_assessment(**_BASE)
    assert sound["state"] == "acceptable"
    assert sound["group_capacity_kn"] == 17_035.2
    overloaded = pile_group.pile_group_assessment(
        **{
            **_BASE,
            "pile_count": 4.0,
            "rows": 2.0,
            "columns": 2.0,
            "spacing_diameters": 2.0,
            "vertical_load_kn": 6_000.0,
            "moment_knm": 9_000.0,
            "group_width_m": 4.0,
            "single_capacity_kn": 1_500.0,
        }
    )
    assert overloaded["state"] == "group_overloaded"
    assert overloaded["extreme_pile_kn"] == 3_750.0


def test_validation() -> None:
    with pytest.raises(ValidationError):
        pile_group.group_efficiency(rows=0.0, columns=4.0, spacing_diameters=3.0)
