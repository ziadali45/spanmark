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


def test_salt_balance_workable() -> None:
    result = freeze_thaw.deicing_salt_balance(
        dose_g_m2=15.0,
        events_per_winter=20,
        deck_area_m2=2_000.0,
        washout_share=0.8,
        residual_limit_g_m2=80.0,
    )
    assert result["seasonal_dose_g_m2"] == 300.0
    assert result["residual_g_m2"] == 60.0
    assert result["salt_spread_kg"] == 600.0
    assert result["residual_to_limit_ratio"] == 0.75
    assert result["state"] == "salt_balance_workable"


def test_salt_residual_high_when_washout_poor() -> None:
    result = freeze_thaw.deicing_salt_balance(
        dose_g_m2=15.0,
        events_per_winter=20,
        deck_area_m2=2_000.0,
        washout_share=0.2,
        residual_limit_g_m2=80.0,
    )
    assert result["residual_g_m2"] == 240.0
    assert result["state"] == "salt_residual_high"


def test_salt_balance_validation() -> None:
    with pytest.raises(ValidationError):
        freeze_thaw.deicing_salt_balance(
            dose_g_m2=15.0,
            events_per_winter=20,
            deck_area_m2=2_000.0,
            washout_share=1.4,
            residual_limit_g_m2=80.0,
        )
