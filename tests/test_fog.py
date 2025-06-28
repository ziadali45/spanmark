from __future__ import annotations

import pytest

from spanmark import fog
from spanmark.errors import ValidationError
from spanmark.geometry import stopping_sight_distance_m


def test_advisory_speed_inverts_stopping_sight() -> None:
    advisory = fog.advisory_speed_kmh(visibility_m=100.0, grade_pct=0.0)
    assert advisory == pytest.approx(68.1)
    assert stopping_sight_distance_m(advisory, 0.0) == pytest.approx(100.0, abs=0.5)
    downhill = fog.advisory_speed_kmh(visibility_m=100.0, grade_pct=-6.0)
    assert downhill < advisory


def test_fog_assessment_states() -> None:
    clear = fog.fog_assessment(
        visibility_m=300.0,
        posted_speed_kmh=80.0,
        grade_pct=0.0,
        fog_signs_working=4,
        fog_signs_total=4,
    )
    assert clear["state"] == "visibility_adequate"
    assert clear["required_sight_m"] == pytest.approx(128.18)
    assert clear["advisory_speed_kmh"] == pytest.approx(80.0)
    reduced = fog.fog_assessment(
        visibility_m=80.0,
        posted_speed_kmh=80.0,
        grade_pct=0.0,
        fog_signs_working=4,
        fog_signs_total=4,
    )
    assert reduced["state"] == "speed_reduction_required"
    assert reduced["advisory_speed_kmh"] == pytest.approx(58.8)
    assert reduced["sight_margin_m"] == pytest.approx(-48.18)


def test_fog_closure_and_sign_failures() -> None:
    dark = fog.fog_assessment(
        visibility_m=30.0,
        posted_speed_kmh=80.0,
        grade_pct=0.0,
        fog_signs_working=0,
        fog_signs_total=4,
    )
    assert dark["state"] == "close_no_signs"
    dense = fog.fog_assessment(
        visibility_m=40.0,
        posted_speed_kmh=30.0,
        grade_pct=0.0,
        fog_signs_working=2,
        fog_signs_total=4,
    )
    assert dense["state"] == "dense_fog_passable"
    with pytest.raises(ValidationError):
        fog.fog_assessment(
            visibility_m=100.0,
            posted_speed_kmh=80.0,
            grade_pct=0.0,
            fog_signs_working=5,
            fog_signs_total=4,
        )
