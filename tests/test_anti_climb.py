"""Tests for anti-climb measures."""

from spanmark.anti_climb import fence_deterrence, parapet_climb_check


def test_fence_deterrence() -> None:
    result = fence_deterrence(
        fence_height_m=2.4,
        has_return=True,
        mesh_aperture_mm=20.0,
        trespass_incidents_per_year=20.0,
    )
    assert result["deterrence_score"] == 1.0
    assert result["expected_incidents_after"] == 2.0


def test_parapet_climb_check() -> None:
    result = parapet_climb_check(parapet_height_m=1.15, horizontal_rails=True)
    assert result["state"] == "parapet_climbable_redetail"


def test_fence_deterrence_bands() -> None:
    strong = fence_deterrence(
        fence_height_m=2.4, has_return=True, mesh_aperture_mm=20.0, trespass_incidents_per_year=20.0
    )
    assert strong["state"] == "fence_deterrence_strong"
    moderate = fence_deterrence(
        fence_height_m=2.4,
        has_return=False,
        mesh_aperture_mm=20.0,
        trespass_incidents_per_year=20.0,
    )
    assert moderate["deterrence_score"] == 0.7
    assert moderate["expected_incidents_after"] == 7.4
    assert moderate["state"] == "fence_deterrence_moderate"
    weak = fence_deterrence(
        fence_height_m=1.2,
        has_return=False,
        mesh_aperture_mm=50.0,
        trespass_incidents_per_year=20.0,
    )
    assert weak["deterrence_score"] == 0.3
    assert weak["expected_incidents_after"] == 14.6
    assert weak["state"] == "fence_deterrence_weak_upgrade"


def test_parapet_climb_bands() -> None:
    moderate = parapet_climb_check(parapet_height_m=1.4, horizontal_rails=True)
    assert moderate["climb_risk_score"] == 0.5
    assert moderate["state"] == "parapet_climb_risk_moderate"
    resistant = parapet_climb_check(parapet_height_m=1.4, horizontal_rails=False)
    assert resistant["climb_risk_score"] == 0.0
    assert resistant["state"] == "parapet_climb_resistant"
