"""Tests for bearing replacement jacking plans."""

from spanmark.bearing_replacement import BearingLine, jacking_plan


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
