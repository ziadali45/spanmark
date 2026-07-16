"""Tests for cyber security posture."""

from spanmark.cyber_security import exposure_score, patch_compliance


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
