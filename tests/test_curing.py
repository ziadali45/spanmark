from __future__ import annotations

import pytest

from spanmark import curing
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {
    "deck_area_m2": 400.0,
    "concrete_temp_c": 20.0,
    "air_temp_c": 20.0,
    "relative_humidity_share": 0.8,
    "wind_speed_kmh": 5.0,
    "required_days": 7,
    "elapsed_days": 3,
}
assess = assess_with(BASE, curing.curing_assessment)


def test_evaporation_rate_from_weather() -> None:
    mild = curing.evaporation_rate_kg_m2_h(
        concrete_temp_c=20.0, air_temp_c=20.0, relative_humidity_share=0.8, wind_speed_kmh=5.0
    )
    assert mild == pytest.approx(0.0801, abs=0.001)
    hot = curing.evaporation_rate_kg_m2_h(
        concrete_temp_c=35.0, air_temp_c=25.0, relative_humidity_share=0.3, wind_speed_kmh=20.0
    )
    assert hot == pytest.approx(2.017, abs=0.01)


def test_compound_and_shortfall() -> None:
    assert curing.compound_litres(deck_area_m2=400.0, coats=1) == pytest.approx(100.0)
    assert curing.curing_shortfall_days(required_days=7, elapsed_days=3) == 4
    assert curing.curing_shortfall_days(required_days=7, elapsed_days=9) == 0


def test_curing_assessment_states() -> None:
    owed = assess()
    assert owed["state"] == "curing_still_owed"
    assert owed["curing_shortfall_days"] == 4
    assert assess(elapsed_days=7)["state"] == "curing_complete"
    caution = assess(
        concrete_temp_c=30.0, air_temp_c=30.0, relative_humidity_share=0.5, wind_speed_kmh=10.0
    )
    assert caution["state"] == "apply_compound_with_the_screed"
    cracking = assess(
        concrete_temp_c=35.0, air_temp_c=25.0, relative_humidity_share=0.3, wind_speed_kmh=20.0
    )
    assert cracking["state"] == "plastic_shrinkage_risk_fog_and_cover_now"


def test_curing_refuses_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(relative_humidity_share=1.4)
    with pytest.raises(ValidationError):
        curing.compound_litres(deck_area_m2=400.0, coats=0)
