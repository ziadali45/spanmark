"""Alkali-silica screening values."""

from __future__ import annotations

import pytest

from spanmark import alkali_silica
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    severe = alkali_silica.alkali_silica_assessment(
        reactivity="reactive",
        cement_alkali_pct=0.9,
        cement_content_kg_m3=380.0,
        expansion_pct=0.12,
        wet_share=0.9,
    )
    assert severe["state"] == "reaction_likely"
    assert severe["alkali_load_kg_m3"] == 3.42
    sound = alkali_silica.alkali_silica_assessment(
        reactivity="non_reactive",
        cement_alkali_pct=0.5,
        cement_content_kg_m3=320.0,
        expansion_pct=0.01,
        wet_share=0.9,
    )
    assert sound["state"] == "acceptable"
    assert sound["alkali_load_kg_m3"] == 1.6


def test_validation() -> None:
    with pytest.raises(ValidationError):
        alkali_silica.alkali_silica_assessment(
            reactivity="magic",
            cement_alkali_pct=0.5,
            cement_content_kg_m3=320.0,
            expansion_pct=0.01,
            wet_share=0.9,
        )
