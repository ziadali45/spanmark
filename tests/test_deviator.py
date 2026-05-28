"""Tests for tendon deviators."""

from spanmark.deviator import deviation_force


def test_deviation_force() -> None:
    result = deviation_force(
        tendon_force_kn=3000.0,
        deviation_angle_deg=10.0,
        saddle_radius_m=3.0,
    )
    assert result["radial_force_kn"] == 522.9345
    assert result["state"] == "deviator_ordinary"
