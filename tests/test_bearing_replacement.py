"""Tests for bearing replacement jacking plans."""

import pytest

from spanmark.bearing_replacement import BearingLine, jacking_plan, possession_window
from spanmark.errors import ValidationError


def _line() -> BearingLine:
    return BearingLine(
        code="P1",
        bearing_count=4,
        reaction_per_bearing_kn=800.0,
        bearing_height_mm=120.0,
        clearance_mm=200.0,
    )


def test_jacking_plan_feasible() -> None:
    result = jacking_plan(_line(), jack_capacity_kn=1000.0, jacks_available=6)
    assert result["total_reaction_kn"] == 3200.0
    assert result["required_capacity_kn"] == 4800.0
    assert result["jacks_required"] == 5
    assert result["state"] == "jacking_plan_feasible"


def test_jacking_plan_insufficient() -> None:
    result = jacking_plan(_line(), jack_capacity_kn=1000.0, jacks_available=4)
    assert result["state"] == "jack_capacity_insufficient"


def test_possession_window() -> None:
    result = possession_window(
        bearings_to_replace=4,
        hours_per_bearing=2.0,
        setup_hours=2.0,
        window_hours=12.0,
    )
    assert result["work_hours"] == 10.0
    assert result["grossed_hours"] == 12.5
    assert result["state"] == "possession_window_too_short"


def test_bearing_line_validation() -> None:
    base = {
        "code": "P1",
        "bearing_count": 4,
        "reaction_per_bearing_kn": 800.0,
        "bearing_height_mm": 120.0,
        "clearance_mm": 200.0,
    }
    with pytest.raises(ValidationError, match="code must not be blank"):
        BearingLine(**{**base, "code": " "})
    with pytest.raises(ValidationError, match="bearing count"):
        BearingLine(**{**base, "bearing_count": 0})
    with pytest.raises(ValidationError, match="reaction must be positive"):
        BearingLine(**{**base, "reaction_per_bearing_kn": 0.0})
    with pytest.raises(ValidationError, match="height must be positive"):
        BearingLine(**{**base, "bearing_height_mm": 0.0})
    with pytest.raises(ValidationError, match="clearance must not be negative"):
        BearingLine(**{**base, "clearance_mm": -1.0})


def test_jacking_plan_clearance_and_errors() -> None:
    tight = BearingLine(
        code="P2",
        bearing_count=4,
        reaction_per_bearing_kn=800.0,
        bearing_height_mm=120.0,
        clearance_mm=100.0,
    )
    result = jacking_plan(tight, jack_capacity_kn=1000.0, jacks_available=6)
    assert result["lift_needed_mm"] == 130.0
    assert result["state"] == "clearance_insufficient_for_lift"
    with pytest.raises(ValidationError, match="at least one jack"):
        jacking_plan(_line(), jack_capacity_kn=1000.0, jacks_available=0)
    with pytest.raises(ValidationError, match="safety factor"):
        jacking_plan(_line(), jack_capacity_kn=1000.0, jacks_available=6, safety_factor=0.5)


def test_possession_window_bands() -> None:
    tight = possession_window(
        bearings_to_replace=4, hours_per_bearing=2.0, setup_hours=2.0, window_hours=14.0
    )
    assert tight["slack_hours"] == 1.5
    assert tight["bearings_per_window"] == 4
    assert tight["state"] == "possession_window_tight"
    adequate = possession_window(
        bearings_to_replace=4, hours_per_bearing=2.0, setup_hours=2.0, window_hours=20.0
    )
    assert adequate["slack_hours"] == 7.5
    assert adequate["state"] == "possession_window_adequate"
    with pytest.raises(ValidationError, match="at least one"):
        possession_window(
            bearings_to_replace=0, hours_per_bearing=2.0, setup_hours=2.0, window_hours=20.0
        )
    with pytest.raises(ValidationError, match=r"contingency share must be in"):
        possession_window(
            bearings_to_replace=4,
            hours_per_bearing=2.0,
            setup_hours=2.0,
            window_hours=20.0,
            contingency_share=1.0,
        )
