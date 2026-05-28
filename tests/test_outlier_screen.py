"""Tests for MAD outlier screening."""

from spanmark.outlier_screen import mad_outliers


def test_mad_outliers() -> None:
    result = mad_outliers(readings=[10.0, 10.2, 9.8, 10.1, 9.9, 10.0, 45.0])
    assert result["outlier_indices"] == [6]
    assert result["state"] == "outliers_quarantined"
