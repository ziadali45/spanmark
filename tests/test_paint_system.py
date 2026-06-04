"""Tests for paint system life."""

from spanmark.paint_system import coating_remaining_life, surface_preparation_grade


def test_coating_remaining_life() -> None:
    result = coating_remaining_life(
        environment="C4",
        age_years=10.0,
        breakdown_share=0.02,
        dry_film_thickness_um=320.0,
    )
    assert result["remaining_life_years"] == 5.0
    assert result["state"] == "coating_serviceable"


def test_surface_preparation_grade() -> None:
    result = surface_preparation_grade(rust_grade="A", coating_system="zinc_rich")
    assert result["preparation_standard"] == "Sa2.5"
