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
