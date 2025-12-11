from __future__ import annotations

import pytest

from spanmark import ndt
from spanmark.errors import ValidationError


def test_half_cell_active_and_fast_in_wet_concrete() -> None:
    result = ndt.half_cell_assessment(
        potential_mv=-420.0,
        active_area_share=0.25,
        resistivity_kohm_cm=6.0,
    )
    assert result["state"] == "active_corrosion_fast"
    assert result["corrosion_rate_band"] == "fast"


def test_half_cell_passive_in_dry_concrete() -> None:
    result = ndt.half_cell_assessment(
        potential_mv=-120.0,
        active_area_share=0.0,
        resistivity_kohm_cm=45.0,
    )
    assert result["state"] == "passive_steel_likely"
    assert result["corrosion_rate_band"] == "slow"


def test_half_cell_rejects_impossible_share() -> None:
    with pytest.raises(ValidationError):
        ndt.half_cell_assessment(
            potential_mv=-300.0,
            active_area_share=1.5,
            resistivity_kohm_cm=12.0,
        )


def test_cover_survey_chlorides_at_steel() -> None:
    # Minimum cover 35 against a 40 specification, front at
    # 38: the front is 3 mm past the shallowest bar.
    result = ndt.cover_survey_assessment(
        mean_cover_mm=48.0,
        minimum_cover_mm=35.0,
        specified_cover_mm=40.0,
        chloride_front_mm=38.0,
    )
    assert result["chloride_margin_mm"] == -3.0
    assert result["cover_shortfall_mm"] == 5.0
    assert result["state"] == "chlorides_reached_steel"


def test_cover_survey_adequate_margin() -> None:
    result = ndt.cover_survey_assessment(
        mean_cover_mm=55.0,
        minimum_cover_mm=46.0,
        specified_cover_mm=40.0,
        chloride_front_mm=18.0,
    )
    assert result["chloride_margin_mm"] == 28.0
    assert result["cover_shortfall_mm"] == 0.0
    assert result["state"] == "cover_adequate"


def test_ndt_coverage_uncalibrated() -> None:
    result = ndt.ndt_coverage(
        elements_total=100,
        elements_tested=60,
        methods_used=2,
        destructive_cores_taken=0,
        readings_per_element_median=20.0,
    )
    assert result["tested_coverage_share"] == 0.6
    assert result["state"] == "ndt_uncalibrated_no_cores"
