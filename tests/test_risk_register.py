"""Tests for risk register analytics."""

import pytest

from spanmark.errors import ValidationError
from spanmark.risk_register import contingency_percentile, expected_exposure


def test_expected_exposure() -> None:
    result = expected_exposure(risks=[(0.5, 100.0), (0.2, 200.0), (0.1, 100.0)])
    assert result["expected_exposure"] == 100.0
    assert result["largest_risk_share"] == 0.5


def test_contingency_percentile() -> None:
    result = contingency_percentile(mean_exposure=100.0, standard_deviation=50.0)
    assert result["contingency"] == 142.0


def test_expected_exposure_bands() -> None:
    concentrated = expected_exposure(risks=[(0.9, 100.0), (0.1, 100.0)])
    assert concentrated["expected_exposure"] == 100.0
    assert concentrated["largest_risk_share"] == 0.9
    assert concentrated["state"] == "exposure_concentrated_single_risk"
    moderate = expected_exposure(risks=[(0.5, 100.0), (0.2, 200.0), (0.1, 100.0)])
    assert moderate["state"] == "exposure_moderately_concentrated"
    diversified = expected_exposure(
        risks=[(0.1, 100.0), (0.1, 100.0), (0.1, 100.0), (0.1, 100.0), (0.1, 100.0)]
    )
    assert diversified["largest_risk_share"] == 0.2
    assert diversified["state"] == "exposure_diversified"
    with pytest.raises(ValidationError, match="at least one risk"):
        expected_exposure(risks=[])
    with pytest.raises(ValidationError, match=r"probability must be in"):
        expected_exposure(risks=[(1.5, 100.0)])


def test_contingency_percentile_bands() -> None:
    p95 = contingency_percentile(mean_exposure=100.0, standard_deviation=50.0, percentile=95.0)
    assert p95["contingency"] == 182.0
    assert p95["coefficient_of_variation"] == 0.5
    assert p95["state"] == "contingency_sized"
    with pytest.raises(ValidationError, match="unsupported percentile"):
        contingency_percentile(mean_exposure=100.0, standard_deviation=50.0, percentile=75.0)
