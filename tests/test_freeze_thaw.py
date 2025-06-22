"""Freeze-thaw screening values."""

from __future__ import annotations

import pytest

from spanmark import freeze_thaw
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    severe = freeze_thaw.freeze_thaw_assessment(
        air_content_pct=2.0,
        saturation_share=0.95,
        cycles_per_year=80.0,
        deicing_salt_share=0.8,
    )
    assert severe["state"] == "scaling_likely"
    assert severe["severity_index"] == 136.8
    sound = freeze_thaw.freeze_thaw_assessment(
        air_content_pct=6.0,
        saturation_share=0.7,
        cycles_per_year=40.0,
        deicing_salt_share=0.3,
    )
    assert sound["state"] == "acceptable"


def test_validation() -> None:
    with pytest.raises(ValidationError):
        freeze_thaw.freeze_thaw_assessment(
            air_content_pct=20.0,
            saturation_share=0.7,
            cycles_per_year=40.0,
            deicing_salt_share=0.3,
        )
