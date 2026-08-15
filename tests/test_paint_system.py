"""Tests for paint system life."""

import pytest

from spanmark.errors import ValidationError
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


def test_coating_life_bands() -> None:
    recoat = coating_remaining_life(
        environment="C4", age_years=10.0, breakdown_share=0.15, dry_film_thickness_um=320.0
    )
    assert recoat["remaining_life_years"] == 5.0
    assert recoat["state"] == "full_recoat_due"
    maintenance = coating_remaining_life(
        environment="C4", age_years=10.0, breakdown_share=0.05, dry_film_thickness_um=320.0
    )
    assert maintenance["state"] == "maintenance_painting_due"
    with pytest.raises(ValidationError, match="unknown environment"):
        coating_remaining_life(
            environment="C9", age_years=1.0, breakdown_share=0.0, dry_film_thickness_um=320.0
        )
    with pytest.raises(ValidationError, match="breakdown share"):
        coating_remaining_life(
            environment="C4", age_years=1.0, breakdown_share=1.5, dry_film_thickness_um=320.0
        )


def test_surface_preparation_bands() -> None:
    plain = surface_preparation_grade(rust_grade="B", coating_system="epoxy")
    assert plain["preparation_standard"] == "Sa2"
    assert plain["state"] == "preparation_specified"
    with pytest.raises(ValidationError, match="unknown rust grade"):
        surface_preparation_grade(rust_grade="Z", coating_system="epoxy")
