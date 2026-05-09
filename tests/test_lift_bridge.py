"""Tests for lift bridge rope balance."""

from spanmark.lift_bridge import rope_tension_balance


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
    from spanmark.lift_bridge import raised_span_wind

    result = raised_span_wind(
        span_length_m=80.0,
        span_depth_m=8.0,
        wind_speed_ms=25.0,
        guide_capacity_kn=1000.0,
    )
    assert result["wind_force_kn"] > 0.0
    assert result["state"] == "raised_span_wind_ordinary"
