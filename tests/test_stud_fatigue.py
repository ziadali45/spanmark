"""Shear stud fatigue life screening."""

from __future__ import annotations

import pytest

from spanmark import stud_fatigue
from spanmark.errors import ValidationError

_BASE = {
    "shear_flow_range_kn_m": 400.0,
    "stud_spacing_m": 0.3,
    "studs_per_section": 3,
    "fatigue_strength_kn": 60.0,
    "cycles_per_year": 200_000.0,
    "design_cycles": 20_000_000.0,
    "age_years": 20.0,
    "design_life_years": 100.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return stud_fatigue.stud_fatigue_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_shear_range() -> None:
    range_kn = stud_fatigue.shear_range_kn(
        shear_flow_range_kn_m=400.0, stud_spacing_m=0.3, studs_per_section=3
    )
    assert range_kn == 40.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["remaining_years"] == 80.0
    assert answer["state"] == "acceptable"
    assert _assess(fatigue_strength_kn=30.0)["state"] == "shear_range_exceeded"
    assert _assess(age_years=110.0, design_life_years=120.0)["state"] == "fatigue_life_exhausted"
    assert _assess(age_years=80.0)["state"] == "remaining_life_short"
    beyond = _assess(design_life_years=15.0, design_cycles=40_000_000.0)
    assert beyond["state"] == "beyond_design_life"


def test_stud_fatigue_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(studs_per_section=0)


def test_spacing_upgrade_extends_life() -> None:
    result = stud_fatigue.stud_spacing_upgrade(
        shear_flow_range_kn_m=400.0,
        current_spacing_m=0.4,
        proposed_spacing_m=0.2,
        studs_per_section=4,
        fatigue_strength_kn=60.0,
        arrangement="uniform_rows",
        cycles_per_year=100_000.0,
        design_cycles=2_000_000.0,
        age_years=5.0,
    )
    assert result["current_shear_range_kn"] == 40.0
    assert result["proposed_shear_range_kn"] == 20.0
    assert result["life_multiplier"] == 8.0
    assert result["state"] == "spacing_upgrade_extends_life"


def test_spacing_upgrade_little_gain() -> None:
    result = stud_fatigue.stud_spacing_upgrade(
        shear_flow_range_kn_m=400.0,
        current_spacing_m=0.4,
        proposed_spacing_m=0.38,
        studs_per_section=4,
        fatigue_strength_kn=60.0,
        arrangement="uniform_rows",
        cycles_per_year=100_000.0,
        design_cycles=5_000_000.0,
        age_years=5.0,
    )
    assert result["state"] == "spacing_change_buys_little_life"
