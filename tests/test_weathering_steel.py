"""Tests for weathering steel suitability."""

from spanmark.weathering_steel import patina_suitability, section_loss_allowance


def test_patina_suitability() -> None:
    result = patina_suitability(
        chloride_deposition_mg_m2_day=10.0,
        time_of_wetness_share=0.3,
    )
    assert result["state"] == "weathering_steel_suitable"


def test_section_loss_allowance() -> None:
    result = section_loss_allowance(
        corrosion_rate_um_per_year=20.0,
        design_life_years=100.0,
        plate_thickness_mm=20.0,
    )
    assert result["section_loss_mm"] == 2.0
    assert result["thickness_share_consumed"] == 0.1
