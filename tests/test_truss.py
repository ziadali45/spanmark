"""Truss member force screening."""

from __future__ import annotations

import pytest

from spanmark import truss


def test_chord_and_diagonal_forces() -> None:
    assert truss.chord_force_kn(bending_moment_knm=10000.0, truss_depth_m=10.0) == 1000.0
    # 45 degree diagonal: shear 1000 becomes 1414 axial.
    diagonal = truss.diagonal_force_kn(shear_kn=1000.0, panel_length_m=10.0, truss_depth_m=10.0)
    assert diagonal == pytest.approx(1414.21, abs=0.1)


def test_fracture_critical_threshold() -> None:
    critical = truss.member_assessment(
        member_force_kn=800.0, member_capacity_kn=1000.0, fracture_critical=True
    )
    assert critical["state"] == "fracture_critical_alert"
    redundant = truss.member_assessment(
        member_force_kn=800.0, member_capacity_kn=1000.0, fracture_critical=False
    )
    assert redundant["state"] == "acceptable"
