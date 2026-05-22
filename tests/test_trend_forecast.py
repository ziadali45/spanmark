"""Tests for trend crossing forecast."""

from spanmark.trend_forecast import linear_trend_crossing


def test_linear_trend_crossing() -> None:
    result = linear_trend_crossing(
        years=[2020.0, 2021.0, 2022.0, 2023.0],
        scores=[90.0, 88.0, 86.0, 84.0],
        threshold_score=70.0,
    )
    assert result["slope_per_year"] == -2.0
    assert result["crossing_year"] == 2030.0
    assert result["state"] == "crossing_projected"
