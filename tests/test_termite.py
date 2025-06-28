from __future__ import annotations

import pytest

from spanmark import termite
from spanmark.errors import ValidationError


def test_sound_depth_loses_each_attacked_face() -> None:
    assert termite.sound_depth_mm(member_depth_mm=300.0, gallery_depth_mm=25.0, faces=2) == 250.0
    assert termite.sound_depth_mm(member_depth_mm=300.0, gallery_depth_mm=25.0, faces=1) == 275.0
    assert termite.sound_depth_mm(member_depth_mm=100.0, gallery_depth_mm=80.0, faces=2) == 0.0
    with pytest.raises(ValidationError):
        termite.sound_depth_mm(member_depth_mm=300.0, gallery_depth_mm=25.0, faces=3)


def test_capacity_falls_with_depth_squared() -> None:
    ratio = termite.capacity_ratio(member_depth_mm=300.0, gallery_depth_mm=30.0, faces=1)
    assert ratio == pytest.approx(0.81)


def test_termite_assessment_states() -> None:
    sound = termite.termite_assessment(member_depth_mm=300.0, gallery_depth_mm=10.0, faces=2)
    assert sound["state"] == "sound_enough"
    assert sound["capacity_ratio"] == pytest.approx(0.8711)
    assert sound["seasons_to_replace"] == pytest.approx(4.79)
    treat = termite.termite_assessment(member_depth_mm=300.0, gallery_depth_mm=25.0, faces=2)
    assert treat["state"] == "treat_and_probe_annually"
    assert treat["seasons_to_replace"] == pytest.approx(2.29)
    replace = termite.termite_assessment(member_depth_mm=300.0, gallery_depth_mm=40.0, faces=2)
    assert replace["state"] == "replace_member"
    assert replace["seasons_to_replace"] == 0.0
