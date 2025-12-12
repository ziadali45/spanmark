"""Deck waterproofing membrane life."""

from __future__ import annotations

import pytest

from spanmark import waterproofing
from spanmark.errors import ValidationError


def test_membrane_life_and_lap_defects() -> None:
    sound = waterproofing.membrane_remaining_life_years(
        membrane_class="spray_applied", age_years=10.0, lap_defects_per_100m=0.0
    )
    assert sound["remaining_life_years"] == 20.0
    assert sound["state"] == "acceptable"
    # 4 defects per 100 m halves effective life: 30/2 - 10 = 5.
    poor = waterproofing.membrane_remaining_life_years(
        membrane_class="spray_applied", age_years=10.0, lap_defects_per_100m=4.0
    )
    assert poor["effective_life_years"] == 15.0
    assert poor["state"] == "workmanship_limited"
    with pytest.raises(ValidationError, match="membrane_class must be one of"):
        waterproofing.membrane_remaining_life_years(
            membrane_class="tar_paper", age_years=1.0, lap_defects_per_100m=0.0
        )


def test_leakage_through_defect() -> None:
    # 10 mm2 hole under 25 mm head: about 363 litres a day.
    leakage = waterproofing.leakage_litres_per_day(defect_area_mm2=10.0, ponding_head_mm=25.0)
    assert leakage == pytest.approx(363.0, abs=5.0)
    assert waterproofing.leakage_litres_per_day(defect_area_mm2=0.0, ponding_head_mm=25.0) == 0.0


def test_renewal_plan_timely() -> None:
    result = waterproofing.membrane_renewal_plan(
        membrane_class="bituminous_sheet",
        age_years=20.0,
        lap_defects_per_100m=0.0,
        deck_area_m2=2_000.0,
        renewal_method="strip_and_replace",
        possession_days=10.0,
        delay_cost_cents_per_day=100_000,
    )
    assert result["remaining_life_years"] == 5.0
    assert result["works_cost_cents"] == 15_600_000.0
    assert result["state"] == "renewal_plan_timely"


def test_renewal_patching_expired() -> None:
    result = waterproofing.membrane_renewal_plan(
        membrane_class="liquid_applied",
        age_years=25.0,
        lap_defects_per_100m=0.0,
        deck_area_m2=2_000.0,
        renewal_method="local_patch_repair",
        possession_days=2.0,
        delay_cost_cents_per_day=100_000,
    )
    assert result["state"] == "patching_expired_membrane"
