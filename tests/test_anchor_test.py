"""Ground anchor proof load and creep screening."""

from __future__ import annotations

import pytest

from spanmark import anchor_test
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "working_load_kn": 1_000.0,
    "proof_load_kn": 1_250.0,
    "borehole_diameter_mm": 150.0,
    "bonded_length_m": 8.0,
    "ultimate_bond_kpa": 600.0,
    "creep_mm_per_cycle": 1.0,
    "head_displacement_mm": 100.0,
    "free_length_m": 12.0,
    "strand_area_mm2": 840.0,
    "modulus_gpa": 195.0,
}


_assess = assess_with(_BASE, anchor_test.anchor_test_assessment)


def test_bond_stress_and_elastic_extension() -> None:
    stress = anchor_test.bond_stress_kpa(
        load_kn=1_250.0, borehole_diameter_mm=150.0, bonded_length_m=8.0
    )
    assert stress == 331.573
    extension = anchor_test.elastic_extension_mm(
        force_kn=1_250.0, length_m=12.0, area_mm2=840.0, modulus_gpa=195.0
    )
    assert extension == 91.5751


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["proof_ratio"] == 1.25
    assert answer["state"] == "acceptable"
    assert _assess(proof_load_kn=1_100.0)["state"] == "proof_load_insufficient"
    assert _assess(ultimate_bond_kpa=300.0)["state"] == "bond_stress_exceeded"
    assert _assess(creep_mm_per_cycle=3.0)["state"] == "creep_rate_high"
    assert _assess(head_displacement_mm=50.0)["state"] == "load_not_reaching_bond"


def test_anchor_test_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(creep_mm_per_cycle=-1.0)


def test_anchor_group_capacity_adequate() -> None:
    result = anchor_test.anchor_group_capacity(
        ground_type="dense_gravel",
        anchor_count=20,
        working_load_kn=500.0,
        borehole_diameter_mm=150.0,
        bonded_length_m=10.0,
        spacing_m=3.0,
        creep_mm_per_cycle=0.5,
        required_total_kn=6_000.0,
    )
    assert result["group_efficiency"] == 0.685
    assert result["group_capacity_kn"] == 6_850.0
    assert result["state"] == "anchor_group_capacity_adequate"


def test_anchor_group_creep_over_limit() -> None:
    result = anchor_test.anchor_group_capacity(
        ground_type="soft_clay",
        anchor_count=20,
        working_load_kn=200.0,
        borehole_diameter_mm=150.0,
        bonded_length_m=10.0,
        spacing_m=3.0,
        creep_mm_per_cycle=1.0,
        required_total_kn=2_000.0,
    )
    assert result["long_term_creep_mm"] == 2.5
    assert result["state"] == "long_term_creep_over_limit"
