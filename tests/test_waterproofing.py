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
