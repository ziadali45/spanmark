from __future__ import annotations

import pytest

from spanmark import carbonation


def test_front_advances_with_square_root_of_age() -> None:
    depth = carbonation.carbonation_depth_mm(coefficient_mm_sqrt_year=4.0, age_years=25.0)
    assert depth == pytest.approx(20.0)
    older = carbonation.carbonation_depth_mm(coefficient_mm_sqrt_year=4.0, age_years=100.0)
    assert older == pytest.approx(40.0)


def test_years_to_cover_inverts_the_law() -> None:
    remaining = carbonation.years_to_cover(
        coefficient_mm_sqrt_year=4.0, cover_mm=40.0, age_years=25.0
    )
    assert remaining == pytest.approx(75.0)
    spent = carbonation.years_to_cover(coefficient_mm_sqrt_year=4.0, cover_mm=40.0, age_years=150.0)
    assert spent == 0.0


def test_carbonation_assessment_states() -> None:
    def assess(measured: float, age: float = 25.0) -> dict[str, object]:
        return carbonation.carbonation_assessment(
            coefficient_mm_sqrt_year=4.0,
            cover_mm=40.0,
            age_years=age,
            measured_depth_mm=measured,
        )

    assert assess(41.0)["state"] == "front_at_bars"
    assert assess(33.0)["state"] == "front_near_bars"
    assert assess(20.0, age=60.0)["state"] == "depassivation_within_horizon"
    assert assess(20.0)["state"] == "cover_adequate"
    assert assess(20.0)["remaining_cover_mm"] == pytest.approx(20.0)
