"""Oxide jacking screening: expansion against gap capacity."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.oxide_jacking import oxide_jacking_assessment, section_loss_projection


def test_expansion_closing_gap() -> None:
    result = oxide_jacking_assessment(
        section_loss_mm=0.5,
        plies=3,
        gap_capacity_mm=6.0,
        fastener_spacing_mm=150.0,
        distortion_mm=2.0,
    )
    assert result["expansion_mm"] == 4.5
    assert result["gap_utilisation"] == 0.75
    assert result["bow_per_metre_mm"] == 13.3333
    assert result["state"] == "expansion_closing_gap"


def test_plies_jacked() -> None:
    result = oxide_jacking_assessment(
        section_loss_mm=1.0,
        plies=3,
        gap_capacity_mm=6.0,
        fastener_spacing_mm=150.0,
        distortion_mm=5.0,
    )
    assert result["expansion_mm"] == 9.0
    assert result["state"] == "plies_jacked"


def test_zero_plies_rejected() -> None:
    with pytest.raises(ValidationError):
        oxide_jacking_assessment(
            section_loss_mm=0.5,
            plies=0,
            gap_capacity_mm=6.0,
            fastener_spacing_mm=150.0,
            distortion_mm=2.0,
        )


def test_section_loss_projection_workable() -> None:
    result = section_loss_projection(
        current_loss_mm=2.0,
        loss_rate_mm_per_year=0.2,
        allowable_loss_mm=6.0,
        coating_remaining_years=3.0,
        inspection_interval_years=5.0,
    )
    assert result["remaining_loss_mm"] == 4.0
    assert result["years_to_allowable"] == 23.0
    assert result["inspections_before_limit"] == 4
    assert result["state"] == "section_loss_projection_workable"


def test_section_loss_limit_before_next_inspection() -> None:
    result = section_loss_projection(
        current_loss_mm=5.5,
        loss_rate_mm_per_year=0.2,
        allowable_loss_mm=6.0,
        coating_remaining_years=0.0,
        inspection_interval_years=5.0,
    )
    assert result["years_to_allowable"] == 2.5
    assert result["state"] == "limit_before_next_inspection"


def test_section_loss_already_exceeded() -> None:
    result = section_loss_projection(
        current_loss_mm=6.5,
        loss_rate_mm_per_year=0.2,
        allowable_loss_mm=6.0,
        coating_remaining_years=3.0,
        inspection_interval_years=5.0,
    )
    assert result["years_to_allowable"] == 0.0
    assert result["state"] == "allowable_loss_already_exceeded"
