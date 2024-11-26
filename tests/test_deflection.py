"""Deflection screening tests."""

from __future__ import annotations

from spanmark import deflection


def test_deflection_scales_with_span() -> None:
    short = deflection.simply_supported_deflection_mm(
        load_kn_per_m=50.0, span_m=20.0, modulus_gpa=35.0, second_moment_m4=0.5
    )
    long = deflection.simply_supported_deflection_mm(
        load_kn_per_m=50.0, span_m=40.0, modulus_gpa=35.0, second_moment_m4=0.5
    )
    assert long > short > 0


def test_camber_includes_creep() -> None:
    assert deflection.required_camber_mm(dead_load_deflection_mm=40.0, creep_factor=0.5) == 60.0
    result = deflection.deflection_assessment(
        load_kn_per_m=10.0, span_m=20.0, modulus_gpa=35.0, second_moment_m4=0.5
    )
    assert result["limit_mm"] == 25.0


def test_point_load_and_frequency() -> None:
    point = deflection.point_load_deflection_mm(
        load_kn=500.0, span_m=20.0, modulus_gpa=35.0, second_moment_m4=0.5
    )
    assert point > 0
    frequency = deflection.natural_frequency_hz(
        span_m=20.0, mass_per_m_kg=10_000.0, modulus_gpa=35.0, second_moment_m4=0.5
    )
    assert frequency > 1.0
