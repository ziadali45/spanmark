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
