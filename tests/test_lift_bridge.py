"""Tests for lift bridge rope balance."""

import pytest

from spanmark.errors import ValidationError
from spanmark.lift_bridge import raised_span_wind, rope_tension_balance


def test_rope_tension_balance() -> None:
    result = rope_tension_balance(
        span_weight_kn=8000.0,
        counterweight_kn=7800.0,
        ropes_total=16,
        rope_capacity_kn=2000.0,
    )
    assert result["imbalance_kn"] == 200.0
    assert result["tension_per_rope_kn"] == 500.0
    assert result["state"] == "lift_span_balanced"


def test_raised_span_wind() -> None:
    result = raised_span_wind(
        span_length_m=80.0,
        span_depth_m=8.0,
        wind_speed_ms=25.0,
        guide_capacity_kn=1000.0,
    )
    assert result["wind_force_kn"] > 0.0
    assert result["state"] == "raised_span_wind_ordinary"


def test_rope_tension_bands() -> None:
    high = rope_tension_balance(
        span_weight_kn=8000.0, counterweight_kn=7800.0, ropes_total=8, rope_capacity_kn=1000.0
    )
    assert high["tension_per_rope_kn"] == 1000.0
    assert high["rope_utilisation"] == 1.0
    assert high["state"] == "lift_rope_utilisation_high"
    imbalanced = rope_tension_balance(
        span_weight_kn=8000.0, counterweight_kn=7000.0, ropes_total=16, rope_capacity_kn=2000.0
    )
    assert imbalanced["imbalance_kn"] == 1000.0
    assert imbalanced["state"] == "lift_span_imbalance_material"
    with pytest.raises(ValidationError, match="at least four lift ropes"):
        rope_tension_balance(
            span_weight_kn=8000.0, counterweight_kn=7800.0, ropes_total=3, rope_capacity_kn=2000.0
        )


def test_raised_span_wind_bands() -> None:
    exceeds = raised_span_wind(
        span_length_m=80.0, span_depth_m=8.0, wind_speed_ms=25.0, guide_capacity_kn=300.0
    )
    assert exceeds["wind_force_kn"] == 392.32
    assert exceeds["guide_utilisation"] > 1.0
    assert exceeds["state"] == "raised_span_wind_exceeds_guides"
    near = raised_span_wind(
        span_length_m=80.0, span_depth_m=8.0, wind_speed_ms=25.0, guide_capacity_kn=500.0
    )
    assert near["guide_utilisation"] == 0.7846
    assert near["state"] == "raised_span_wind_limit_near"
