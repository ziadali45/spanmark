"""Tests for cyber security posture."""

import pytest

from spanmark.cyber_security import exposure_score, patch_compliance
from spanmark.errors import ValidationError


def test_exposure_score() -> None:
    result = exposure_score(
        internet_facing_systems=8,
        total_systems=10,
        unpatched_critical=10,
        segmented_share=0.0,
    )
    assert result["exposure_score"] == 0.9
    assert result["state"] == "cyber_exposure_high_remediate"


def test_patch_compliance() -> None:
    result = patch_compliance(
        systems_patched_within_sla=96,
        total_systems=100,
        mean_days_to_patch=10.0,
    )
    assert result["state"] == "patching_healthy"


def test_exposure_score_bands() -> None:
    moderate = exposure_score(
        internet_facing_systems=5, total_systems=10, unpatched_critical=0, segmented_share=0.0
    )
    assert moderate["exposure_score"] == 0.45
    assert moderate["state"] == "cyber_exposure_moderate"
    managed = exposure_score(
        internet_facing_systems=1, total_systems=10, unpatched_critical=0, segmented_share=1.0
    )
    assert managed["exposure_score"] == 0.05
    assert managed["state"] == "cyber_exposure_managed"
    with pytest.raises(ValidationError, match=r"segmented share must be in"):
        exposure_score(internet_facing_systems=1, total_systems=10, segmented_share=1.5)


def test_patch_compliance_bands() -> None:
    lagging = patch_compliance(
        systems_patched_within_sla=85, total_systems=100, mean_days_to_patch=20.0
    )
    assert lagging["compliance_share"] == 0.85
    assert lagging["state"] == "patching_lagging"
    failing = patch_compliance(
        systems_patched_within_sla=50, total_systems=100, mean_days_to_patch=40.0
    )
    assert failing["compliance_share"] == 0.5
    assert failing["state"] == "patching_failing_escalate"
